#!/usr/bin/env zsh
# Tests for op-secrets.zsh, with a made-up `op` in place of 1Password.
# Run: zsh -f plugins/tests/op-secrets-test.zsh

here=${0:A:h}
tmp=$(mktemp -d)
state=$tmp/state err=$tmp/err
failed=0

source $here/../op-secrets.zsh
_OP_SECRETS_ROWS_CACHE=$tmp/cache/rows.tsv
_op_secrets_launch_1password() { return 0 }

# The made-up 1Password: every call fails while the state file says "locked".
op() {
	[[ $(<$state) == unlocked ]] || { print -u2 "op: 1Password is locked"; return 1 }
	case $1 in
	item) print '[{"title":"Other Token"},{"title":"my api-key"}]' ;;
	read) print -r -- "value of ${${2#op://*/}%/credential}" ;;
	esac
}

check() {
	local name=$1
	shift
	if "$@"; then
		print "ok    $name"
	else
		print "FAIL  $name"
		[[ -s $err ]] && sed 's/^/        /' $err
		failed=1
	fi
}

said() { grep -qF -- "$1" $err }
loaded() { [[ $MY_API_KEY == "value of my api-key" && $OTHER_TOKEN == "value of Other Token" ]] }
not_loaded() { [[ -z $MY_API_KEY && -z $OTHER_TOKEN && -z $OP_INJECTED_VARS ]] }

# A new shell: no secrets, no cache, and a startup fetch that waits $1 seconds.
# zsh runs preexec hooks in a script too, so take the hook out: each test
# calls _op_secrets_drain itself, as the first command would.
new_shell() {
	unset MY_API_KEY OTHER_TOKEN OP_INJECTED_VARS
	rm -rf -- $tmp/cache
	: >| $err
	KSP_PLUGIN_OP_SECRETS_BOOT_WAIT=$1 _op_secrets_start
	add-zsh-hook -d preexec _op_secrets_drain
}

print unlocked >| $state
new_shell 20
_op_secrets_drain 2>$err
check "unlocked at startup: the first command gets the secrets" loaded
check "unlocked at startup: nothing is printed" test ! -s $err

print locked >| $state
new_shell 0
sleep 1
print unlocked >| $state
_op_secrets_drain 2>$err
check "locked at startup, unlocked by the first command: the retry loads them" loaded
check "locked at startup, unlocked by the first command: it says it tries again" said "trying again before this command runs"
check "locked at startup, unlocked by the first command: it says what it loaded" said "loaded 2 secrets from vault 'Employee' (2 new)"

print locked >| $state
new_shell 0
sleep 1
_op_secrets_drain 2>$err
check "still locked at the first command: the command still runs" test $? -eq 0
check "still locked at the first command: no secrets" not_loaded
check "still locked at the first command: it says the command runs without them" said "this command runs without them"
check "still locked at the first command: it says to unlock 1Password" said "1. Open 1Password and unlock it."
check "still locked at the first command: it says to run refresh-op-secrets" said "2. Run refresh-op-secrets in this shell."

print locked >| $state
new_shell 20
( sleep 2; print unlocked >| $state ) &
_op_secrets_drain 2>$err
wait
check "fetch still running at the first command: it says the command is held" said "holding this command until the secrets load"
check "fetch still running at the first command: the secrets load once unlocked" loaded
check "fetch still running at the first command: no retry is needed" eval '! said "trying again"'

print locked >| $state
unset MY_API_KEY OTHER_TOKEN OP_INJECTED_VARS
refresh-op-secrets >/dev/null 2>$err
check "refresh-op-secrets while locked: it fails" test $? -ne 0
check "refresh-op-secrets while locked: it says to unlock and run it again" said "Open 1Password and unlock it, then run refresh-op-secrets again."

print unlocked >| $state
out=$(refresh-op-secrets 2>$err)
check "refresh-op-secrets while unlocked: it says what it loaded" test "$out" = "refresh-op-secrets: loaded 2 secrets from vault 'Employee' (2 new)."

# No EXIT trap: the background fetch would run it too, and delete the folder.
rm -rf -- $tmp
exit $failed
