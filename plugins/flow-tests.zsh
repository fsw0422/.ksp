# Shell commands for the flow-tests skill.
#
#   flow-map-stale [folder of maps] [--draw]
#
# Says which flow maps the skills would draw differently now, such as after a
# pull of skills changed on another computer, and which flows need a walk
# again. --draw draws those maps again, parents first. Without a folder, it
# takes the nearest flow-map folder: in this folder or one above it, such as
# ~/projects/shop/flow-map from ~/projects/shop/shop-frontend.

flow-map-stale() {
	local folder dir=$PWD
	if [[ -n $1 && $1 != -* ]]; then
		folder=$1
		shift
	else
		while [[ -z $folder ]]; do
			[[ -d $dir/flow-map ]] && folder=$dir/flow-map
			[[ $dir == / ]] && break
			dir=${dir:h}
		done
	fi
	if [[ -z $folder ]]; then
		print -u2 "flow-map-stale: no flow-map folder here or above. Give one: flow-map-stale <folder of maps> [--draw]"
		return 1
	fi
	python3 -I ~/.ksp/skills/flow-tests/scripts/stale_maps.py "$folder" "$@"
}
