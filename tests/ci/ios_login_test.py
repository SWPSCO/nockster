import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('ios_login', Path(__file__).resolve().parents[2] / 'scripts/ci/ios-login-tests.py')
login = importlib.util.module_from_spec(spec)
spec.loader.exec_module(login)


def runtime(version, models=login.MODELS, available=True):
    return {
        'identifier': 'com.apple.CoreSimulator.SimRuntime.iOS-' + version.replace('.', '-'),
        'version': version,
        'isAvailable': available,
        'supportedDeviceTypes': [
            {'identifier': 'com.apple.CoreSimulator.SimDeviceType.' + model} for model in models
        ],
    }


class LoginRuntimeTests(unittest.TestCase):
    def test_latest_available_ios_27_runtime_supports_both_devices(self):
        selected = runtime('27.2')
        self.assertEqual(login.login_runtime([
            runtime('28.0'), runtime('27.4', available=False),
            runtime('27.3', ('iPhone-Duo',)), selected, runtime('27.0'),
        ]), selected)

    def test_missing_runtime_reports_required_devices(self):
        with self.assertRaisesRegex(SystemExit, 'iOS 27.*iPhone-17.*iPad-A16'):
            login.login_runtime([runtime('26.2'), runtime('27.0', ('iPhone-17',))])
