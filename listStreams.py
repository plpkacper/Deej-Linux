#!/usr/bin/env python3
import subprocess

def get_sink_inputs():
    """Return dict of app_name -> list of sink input IDs"""
    result = subprocess.run(['pactl', 'list', 'sink-inputs'], capture_output=True, text=True)
    lines = result.stdout.splitlines()
    sink_inputs = {}
    current_id = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("Sink Input #"):
            current_id = stripped.split("#")[1]
        elif stripped.startswith("application.name =") and current_id is not None:
            # raw name
            raw_name = stripped.split('=', 1)[1].strip().strip('"')
            # lowercase cleaned name for config matching
            clean_name = raw_name.lower()
            sink_inputs.setdefault(raw_name, []).append(current_id)
    return sink_inputs

def main():
    sink_inputs = get_sink_inputs()
    print("Active PulseAudio streams:")
    for raw_name, ids in sink_inputs.items():
        print(f"- Raw Name: '{raw_name}' | Sink IDs: {ids} | Config Name: '{raw_name.lower()}'")

if __name__ == "__main__":
    main()
