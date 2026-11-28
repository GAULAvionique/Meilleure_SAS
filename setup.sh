#! /usr/bin/env bash

## This script setups the environment.

# Makes it stop on fails and errors
set -euo pipefail

# sets CWD to repo root
cd "$(dirname "$0")"


dev=false
check=false
for arg in "$@"; do
	case "$arg" in
		--dev)        dev=true ;;
		-C|--check)   check=true ;;
		-h|--help)    echo "usage: $0 [--dev] [-C|--check]"; exit 0 ;;
		*)            echo "unknown option: $arg" >&2; exit 2 ;;
	esac
done

pin=$(tr -d '[:space:]' < .python-version)

## checks the venv
venv_ok=false
if [[ -d .venv ]]; then
	# the pinned python is in the venv and starts
	if [[ -x ".venv/bin/python$pin" ]] && ".venv/bin/python$pin" -c 'pass' 2>/dev/null; then
		echo "python$pin is properly installed"
		venv_ok=true
	else
		echo "python$pin missing or broken in .venv"
	fi
else
	echo "no .venv found"
fi

# --check only reports, it never builds or installs
if $check; then
	if $venv_ok; then
		exit 0
	fi
	exit 78
fi

## builds the venv, only when it isn't usable
if ! $venv_ok; then
	echo "building .venv..."
	rm -rf .venv
	if "python$pin" -c 'pass' >/dev/null 2>&1; then
		"python$pin" -m venv .venv
	elif command -v mise >/dev/null 2>&1; then
		mise install "python@$pin"
		mise exec "python@$pin" -- python -m venv .venv
	else
		echo "python$pin not found, and mise isn't available to install it" >&2
		exit 69
	fi
fi

## installs dependencies, every run, so changes to the requirements files get picked up
echo "Installing dependencies..."
.venv/bin/python -m pip install -r requirements.txt
if $dev; then
	echo "Installing dev dependencies..."
	.venv/bin/python -m pip install -r requirements-dev.txt
fi
