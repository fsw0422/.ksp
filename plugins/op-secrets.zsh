# Self-contained secrets: refresh-op-secrets is the single source of truth.
# Every tmux pane and IDE terminal (VS Code, JetBrains) loads secrets from
# 1Password at startup; other shells never touch 1Password. Nothing is shared
# through tmux and nothing propagates between shells.
#
# Startup is asynchronous so the prompt appears instantly: a background job
# fetches the values while a one-shot preexec hook makes the first command
# wait for it, so no command ever runs without the secrets. The item list
# (variable names and titles — never values) is cached on disk to skip the
# ~3s `op item list`; new or renamed items are picked up by running
# refresh-op-secrets, which relists live and rewrites the cache.
#
# The background job waits KSP_PLUGIN_OP_SECRETS_BOOT_WAIT seconds (120 by
# default) for 1Password to unlock. If it gives up, such as after a boot where
# 1Password stayed locked, the first command tries once more in the
# foreground and says what it is doing. If that fails too, it prints the steps
# to load the secrets by hand, and the command runs without them.
KSP_PLUGIN_OP_SECRETS_VAULT=${KSP_PLUGIN_OP_SECRETS_VAULT:-Employee}
_OP_SECRETS_ROWS_CACHE="$HOME/.cache/op-secrets/rows.tsv"

_op_secret_rows_live() {
	setopt localoptions pipefail
	op item list --vault "$KSP_PLUGIN_OP_SECRETS_VAULT" --categories "API Credential" --format json | jq -r 'sort_by(.title)[] | [(.title | ascii_upcase | gsub("[^A-Z0-9]+"; "_") | gsub("^_+|_+$"; "")), .title] | @tsv'
}

_op_secrets_rows() {
	if [[ -s "$_OP_SECRETS_ROWS_CACHE" ]]; then
		cat -- "$_OP_SECRETS_ROWS_CACHE"
		return 0
	fi
	local rows
	rows=$(_op_secret_rows_live) || return 1
	[[ -n "$rows" ]] || return 1
	_op_secrets_write_cache "$rows"
	print -r -- "$rows"
}

_op_secrets_write_cache() {
	local tmp="$_OP_SECRETS_ROWS_CACHE.$$"
	mkdir -p "${_OP_SECRETS_ROWS_CACHE:h}"
	chmod 700 "${_OP_SECRETS_ROWS_CACHE:h}" 2>/dev/null
	print -r -- "$1" >| "$tmp" || return 1
	chmod 600 "$tmp" 2>/dev/null
	mv -f -- "$tmp" "$_OP_SECRETS_ROWS_CACHE"
}

_op_secrets_var_ok() {
	[[ $1 =~ '^[A-Z0-9][A-Z0-9_]*$' ]] || return 1
	case $1 in
	PATH|FPATH|CDPATH|MANPATH|MODULE_PATH|HOME|SHELL|ZDOTDIR|IFS|ENV|TMPDIR|PS1|PS2|PS3|PS4|PROMPT|RPROMPT|LD_*|DYLD_*) return 1 ;;
	esac
	return 0
}

_op_secrets_launch_1password() {
	if [[ "$OSTYPE" == darwin* ]]; then
		pgrep -x 1Password >/dev/null 2>&1 && return 0
		open -gja 1Password 2>/dev/null && sleep 3
	elif command -v 1password >/dev/null 2>&1; then
		pgrep -x 1password >/dev/null 2>&1 && return 0
		1password --silent >/dev/null 2>&1 &!
		sleep 3
	fi
	return 0
}

_op_secrets_read_all() {
	local sep=$1 var title value fd first=1 i ok=1
	local -a names fds fvars
	local -A vals seen
	while IFS=$'\t' read -r var title; do
		if ! _op_secrets_var_ok "$var"; then
			print -u2 "op-secrets: skipping '$title' (unsafe variable name '$var')."
			continue
		fi
		# Two titles can normalize to the same name ("my api-key"/"my api key");
		# silently overwriting would export the wrong credential.
		if [[ -n "${seen[$var]}" ]]; then
			print -u2 "op-secrets: skipping '$title' ('$var' collides with '${seen[$var]}')."
			continue
		fi
		seen[$var]=$title
		names+=("$var")
		if (( first )); then
			first=0
			value=$(op read "op://$KSP_PLUGIN_OP_SECRETS_VAULT/$title/credential" 2>/dev/null) || return 1
			[[ -n "$value" ]] || return 1
			vals[$var]=$value
		else
			exec {fd}< <(op read "op://$KSP_PLUGIN_OP_SECRETS_VAULT/$title/credential" 2>/dev/null)
			fds+=("$fd")
			fvars+=("$var")
		fi
	done
	(( ${#names} )) || return 1
	for (( i = 1; i <= ${#fds}; i++ )); do
		fd=${fds[i]}
		value=$(cat <&$fd)
		exec {fd}<&-
		if [[ -n "$value" ]]; then
			vals[${fvars[i]}]=$value
		else
			ok=0
		fi
	done
	(( ok )) || return 1
	for var in $names; do
		print -r -- "$sep $var"
		print -r -- "${vals[$var]}"
	done
	print -r -- "$sep ."
}

_op_secrets_emit() {
	local sep=$1 deadline=$2 rows
	_op_secrets_launch_1password
	while :; do
		if rows=$(_op_secrets_rows) && [[ -n "$rows" ]] && _op_secrets_read_all "$sep" <<< "$rows"; then
			return 0
		fi
		rm -f -- "$_OP_SECRETS_ROWS_CACHE"
		(( $(date +%s) >= deadline )) && return 1
		sleep 3
	done
}

_op_secrets_apply() {
	local sep=$1 line cur="" complete=0 first_line=1
	local -a names
	local -A new_vals
	while IFS= read -r line; do
		if [[ "$line" == "$sep ." ]]; then
			complete=1
			break
		elif [[ "$line" == "$sep "* ]]; then
			cur=${line#"$sep "}
			if ! _op_secrets_var_ok "$cur"; then
				cur=""
				continue
			fi
			names+=("$cur")
			new_vals[$cur]=""
			first_line=1
		elif [[ -n "$cur" ]]; then
			if (( first_line )); then
				new_vals[$cur]="$line"
				first_line=0
			else
				new_vals[$cur]+=$'\n'"$line"
			fi
		fi
	done
	(( complete && ${#names} )) || return 1

	# Snapshot current values so the summary can report what changed.
	local -A prev_vals
	local var stale prev_manifest="$OP_INJECTED_VARS"
	for var in ${(s: :)prev_manifest}; do
		prev_vals[$var]="${(P)var}"
	done

	local added=0 updated=0 removed=0
	for var in $names; do
		export "$var=${new_vals[$var]}"
		if [[ " $prev_manifest " == *" $var "* ]]; then
			[[ "${prev_vals[$var]}" != "${new_vals[$var]}" ]] && (( updated++ ))
		else
			(( added++ ))
		fi
	done
	# Unset vars from the previous manifest whose op item no longer exists.
	for stale in ${(s: :)prev_manifest}; do
		[[ " ${(j: :)names} " == *" $stale "* ]] || { unset "$stale"; (( removed++ )); }
	done
	export OP_INJECTED_VARS="${(j: :)names}"

	local -a changes
	(( added ))   && changes+=("$added new")
	(( updated )) && changes+=("$updated updated")
	(( removed )) && changes+=("$removed removed")
	local summary="no changes"
	(( ${#changes} )) && summary="${(j:, :)changes}"
	_OP_SECRETS_SUMMARY="loaded ${#names} secrets from vault '$KSP_PLUGIN_OP_SECRETS_VAULT' ($summary)"
	return 0
}

# List, cache, read and apply in this shell, with no retry. Returns 1 when
# the list fails, 2 when the vault has no items, 3 when a value can't be read.
_op_secrets_load_now() {
	local rows sep out
	rows=$(_op_secret_rows_live) || return 1
	[[ -n "$rows" ]] || return 2
	_op_secrets_write_cache "$rows"
	sep=$(uuidgen)
	out=$(_op_secrets_read_all "$sep" <<< "$rows") || return 3
	_op_secrets_apply "$sep" <<< "$out" || return 3
}

# The startup fetch gave up, such as after a boot where 1Password stayed
# locked past the wait. The user is at the keyboard now, so try once more in
# the foreground, where the 1Password prompt can be answered.
_op_secrets_retry() {
	print -u2 "op-secrets: the secrets did not load when this shell started (1Password was locked or not ready)."
	print -u2 "op-secrets: trying again before this command runs. Unlock 1Password, or approve its prompt."
	_op_secrets_launch_1password
	_op_secrets_load_now
	case $? in
	0)
		print -u2 "op-secrets: $_OP_SECRETS_SUMMARY."
		return 0
		;;
	2)
		print -u2 "op-secrets: vault '$KSP_PLUGIN_OP_SECRETS_VAULT' has no API Credential items, so there is nothing to load."
		return 1
		;;
	esac
	print -u2 -l \
		"op-secrets: the secrets are still not loaded, so this command runs without them. To fix it:" \
		"  1. Open 1Password and unlock it." \
		"  2. Run refresh-op-secrets in this shell." \
		"  3. Start this command again, since it began without the secrets."
	return 1
}

_op_secrets_drain() {
	[[ -n "$_OP_SECRETS_FD" ]] || return 0
	local fd=$_OP_SECRETS_FD sep=$_OP_SECRETS_SEP
	local left=$(( ${_OP_SECRETS_DEADLINE:-0} - $(date +%s) ))
	local -a reply
	unset _OP_SECRETS_FD _OP_SECRETS_SEP _OP_SECRETS_DEADLINE
	whence add-zsh-hook >/dev/null && add-zsh-hook -d preexec _op_secrets_drain
	# The startup fetch is still running, so this command is about to wait
	# for it: say so, or the shell just looks frozen.
	if zmodload zsh/zselect 2>/dev/null && ! zselect -t 100 -r $fd; then
		if (( left > 0 )); then
			print -u2 "op-secrets: holding this command until the secrets load. Unlock 1Password, or approve its prompt (waits up to ${left}s more)."
		else
			print -u2 "op-secrets: holding this command until the secrets load. Answer the 1Password prompt."
		fi
	fi
	if _op_secrets_apply "$sep" <&$fd; then
		exec {fd}<&-
		return 0
	fi
	exec {fd}<&-
	_op_secrets_retry
	return 0
}

refresh-op-secrets() {
	# Cancel any pending async startup fetch: this run supersedes it.
	if [[ -n "$_OP_SECRETS_FD" ]]; then
		exec {_OP_SECRETS_FD}<&-
		unset _OP_SECRETS_FD _OP_SECRETS_SEP _OP_SECRETS_DEADLINE
		whence add-zsh-hook >/dev/null && add-zsh-hook -d preexec _op_secrets_drain
	fi
	_op_secrets_load_now
	case $? in
	0) print -r -- "refresh-op-secrets: $_OP_SECRETS_SUMMARY." ;;
	2)
		print -u2 "refresh-op-secrets: no API Credential items in vault '$KSP_PLUGIN_OP_SECRETS_VAULT'."
		return 1
		;;
	*)
		print -u2 "refresh-op-secrets: failed to load secrets. Open 1Password and unlock it, then run refresh-op-secrets again."
		return 1
		;;
	esac
}

_op_secrets_wanted_env() {
	# An IDE launched from a tmux pane (`open -na ...`) inherits TMUX, so every
	# helper shell it spawns (`zsh -ilc ...` for env resolution, extension and
	# tool shells) would otherwise look like a tmux pane and each fire its own
	# batch of 1Password prompts. Only real terminals qualify: no `-c` command
	# shells, no env-resolution pass, and stdin must be a tty.
	[[ -n "$ZSH_EXECUTION_STRING" ]] && return 1
	[[ -n "$VSCODE_RESOLVING_ENVIRONMENT" ]] && return 1
	[[ -t 0 ]] || return 1
	[[ -n "$TMUX" ]] && return 0
	[[ "$TERM_PROGRAM" == vscode ]] && return 0
	[[ "$TERMINAL_EMULATOR" == JetBrains-JediTerm ]] && return 0
	return 1
}

# Start the background fetch, and make the first command wait for it.
_op_secrets_start() {
	autoload -Uz add-zsh-hook
	_OP_SECRETS_SEP=$(uuidgen)
	_OP_SECRETS_DEADLINE=$(( $(date +%s) + ${KSP_PLUGIN_OP_SECRETS_BOOT_WAIT:-120} ))
	exec {_OP_SECRETS_FD}< <(_op_secrets_emit "$_OP_SECRETS_SEP" "$_OP_SECRETS_DEADLINE" 2>/dev/null)
	add-zsh-hook preexec _op_secrets_drain
}

if [[ -o interactive ]] && _op_secrets_wanted_env; then
	_op_secrets_start
fi
