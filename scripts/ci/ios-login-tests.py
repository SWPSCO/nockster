#!/usr/bin/env python3
"""Run the bundled wallet's login regression on a disposable simulator.

Requires `npm run mobile:sync` and Xcode 27 with an iOS 27 simulator runtime.
Usage: python3 scripts/ci/ios-login-tests.py /tmp/nockster-ios-login iPhone-17
"""

import json
from pathlib import Path
import subprocess
import sys


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def login_runtime(runtimes, device_type):
    candidates = [
        runtime for runtime in runtimes
        if runtime["isAvailable"]
        and runtime["identifier"].startswith("com.apple.CoreSimulator.SimRuntime.iOS-27-")
        and any(device["identifier"] == device_type for device in runtime["supportedDeviceTypes"])
    ]
    if not candidates:
        raise SystemExit(f"Install an iOS 27 runtime that supports {device_type}")
    return max(candidates, key=lambda runtime: tuple(map(int, runtime["version"].split("."))))


def main():
    build_root = Path(sys.argv[1]).resolve()
    build_root.mkdir(parents=True, exist_ok=True)
    runtimes = json.loads(output("xcrun", "simctl", "list", "runtimes", "--json"))["runtimes"]
    model = sys.argv[2]
    device_type = f"com.apple.CoreSimulator.SimDeviceType.{model}"
    runtime = login_runtime(runtimes, device_type)
    print(f"Testing on {runtime['name']} with {model}", flush=True)
    device = output(
        "xcrun", "simctl", "create", f"Nockster login test {model}",
        device_type, runtime["identifier"],
    )
    try:
        subprocess.run([
            "xcodebuild", "test", "-project", "apps/mobile/ios/App/App.xcodeproj",
            "-scheme", "AppTests", "-parallel-testing-enabled", "NO",
            "-destination", f"platform=iOS Simulator,id={device}",
            "-test-timeouts-enabled", "YES", "-maximum-test-execution-time-allowance", "120",
            "-derivedDataPath", str(build_root / "derived"),
            "-resultBundlePath", str(build_root / "login.xcresult"),
            "CODE_SIGNING_ALLOWED=NO",
        ], check=True)
    finally:
        subprocess.run(["xcrun", "simctl", "shutdown", device], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["xcrun", "simctl", "delete", device], check=True)


if __name__ == "__main__":
    main()
