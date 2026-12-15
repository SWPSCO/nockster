#!/usr/bin/env python3
"""Run the bundled wallet's login regression on disposable review-device simulators.

Requires `npm run mobile:sync` and Xcode 27 with an iOS 27 simulator runtime.
Usage: python3 scripts/ci/ios-login-tests.py /tmp/nockster-ios-login
"""

import json
from pathlib import Path
import subprocess
import sys


def output(*args):
    return subprocess.check_output(args, text=True).strip()


MODELS = ("iPhone-17", "iPad-A16")


def login_runtime(runtimes):
    required = {f"com.apple.CoreSimulator.SimDeviceType.{model}" for model in MODELS}
    candidates = [
        runtime for runtime in runtimes
        if runtime["isAvailable"]
        and runtime["identifier"].startswith("com.apple.CoreSimulator.SimRuntime.iOS-27-")
        and required.issubset(device["identifier"] for device in runtime["supportedDeviceTypes"])
    ]
    if not candidates:
        raise SystemExit(f"Install an iOS 27 runtime that supports {' and '.join(MODELS)}")
    return max(candidates, key=lambda runtime: tuple(map(int, runtime["version"].split("."))))


def main():
    build_root = Path(sys.argv[1]).resolve()
    build_root.mkdir(parents=True, exist_ok=True)
    runtimes = json.loads(output("xcrun", "simctl", "list", "runtimes", "--json"))["runtimes"]
    runtime = login_runtime(runtimes)
    print(f"Testing on {runtime['name']} with {', '.join(MODELS)}", flush=True)
    devices = []
    try:
        for model in MODELS:
            devices.append(output(
                "xcrun", "simctl", "create", f"Nockster login test {model}",
                f"com.apple.CoreSimulator.SimDeviceType.{model}", runtime["identifier"],
            ))
        command = [
            "xcodebuild", "test", "-project", "apps/mobile/ios/App/App.xcodeproj",
            "-scheme", "AppTests", "-parallel-testing-enabled", "NO",
            "-disable-concurrent-destination-testing",
            "-test-timeouts-enabled", "YES", "-maximum-test-execution-time-allowance", "120",
            "-derivedDataPath", str(build_root / "derived"),
            "-resultBundlePath", str(build_root / "login.xcresult"),
            "CODE_SIGNING_ALLOWED=NO",
        ]
        for device in devices:
            command.extend(["-destination", f"platform=iOS Simulator,id={device}"])
        subprocess.run(command, check=True)
    finally:
        for device in devices:
            subprocess.run(["xcrun", "simctl", "shutdown", device], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["xcrun", "simctl", "delete", device], check=True)


if __name__ == "__main__":
    main()
