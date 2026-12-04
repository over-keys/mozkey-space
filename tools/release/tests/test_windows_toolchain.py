"""Native toolset selection regression tests; no Windows runner required."""
import importlib.util
import json
import os
import sys
from pathlib import Path
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('vs_util', ROOT / 'src/build_tools/vs_util.py')
vs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vs)


class WindowsToolchainTest(unittest.TestCase):
    def invoke(self, env):
        process = mock.Mock()
        process.communicate.return_value = (json.dumps({'VCTOOLSVERSION': '14.44.35207'}).encode(), None)
        process.wait.return_value = 0
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(vs, 'get_vcvarsall', return_value=Path('VC/Auxiliary/Build/vcvarsall.bat')) as find, mock.patch.object(vs.subprocess, 'Popen', return_value=process) as run:
            result = vs.get_vs_env_vars('arm64')
            return result, find.call_args, run.call_args

    def test_unpinned_behavior_unchanged(self):
        _, find, run = self.invoke({})
        self.assertEqual(find.args, ('arm64', None))
        self.assertNotIn('-vcvars_ver', run.args[0])

    def test_qt_shares_exact_bazel_toolset(self):
        result, find, run = self.invoke({'BAZEL_VC': 'selected/VC', 'BAZEL_VC_FULL_VERSION': '14.44.35207'})
        self.assertEqual(find.args, ('arm64', str(Path('selected/VC/Auxiliary/Build/vcvarsall.bat'))))
        self.assertIn('arm64 -vcvars_ver=14.44.35207>nul', run.args[0])
        self.assertEqual(result['VCTOOLSVERSION'], '14.44.35207')

    def test_invalid_version_rejected_before_shell(self):
        for version in ('14.44&whoami', '14.44\n', 'latest', '14'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                self.invoke({'BAZEL_VC_FULL_VERSION': version})

    def test_workflow_activation_checks_windows_uppercase_environment(self):
        # Windows os.environ uppercases keys. JSON restores an ordinary,
        # case-sensitive dict, not Windows' case-insensitive environment mapping.
        text = (ROOT / 'tools/release/Prepare-WindowsToolchain.ps1').read_text()
        line = next(line.strip() for line in text.splitlines()
                    if 'ARM64_MSVC_TOOLSET=' in line)
        code = line[len('python -c "'):-1]
        for actual in ('14.44.35207', '14.44.35207/', '14.44.35207' + chr(92)):
            with self.subTest(actual=actual), mock.patch.dict(os.environ, {'BAZEL_VC_FULL_VERSION': '14.44.35207'}, clear=True), mock.patch.dict(sys.modules, {'vs_util': vs}), mock.patch.object(vs, 'get_vs_env_vars', return_value={'VCTOOLSVERSION': actual}), mock.patch('builtins.print'), mock.patch.object(sys, 'path', sys.path.copy()):
                exec(compile(code, '<workflow activation check>', 'exec'), {})
        for env in ({}, {'VCTOOLSVERSION': '14.52.37025'}):
            with self.subTest(env=env), mock.patch.dict(os.environ, {'BAZEL_VC_FULL_VERSION': '14.44.35207'}, clear=True), mock.patch.dict(sys.modules, {'vs_util': vs}), mock.patch.object(vs, 'get_vs_env_vars', return_value=env), mock.patch.object(sys, 'path', sys.path.copy()), self.assertRaises(AssertionError):
                exec(compile(code, '<workflow activation check>', 'exec'), {})

    def test_x64_workflows_use_the_upstream_llvm22_dependency_without_bypasses(self):
        offline = (ROOT / '.github/workflows/secure-offline.yaml').read_text()
        candidate = (ROOT / '.github/workflows/windows-release-candidate.yml').read_text()
        updates = (ROOT / 'src/build_tools/update_deps.py').read_text()
        for arch in ('x86_64', 'aarch64'):
            self.assertIn(f'llvmorg-22.1.8/clang+llvm-22.1.8-{arch}-pc-windows-msvc.tar.xz', updates)
        for workflow in (offline, candidate):
            self.assertIn('windows-2025', workflow)
            self.assertIn('python build_tools/update_deps.py', workflow)
            self.assertNotIn('Select-Windows2022X64Toolchain.ps1', workflow)
            self.assertNotIn('_ALLOW_COMPILER_AND_STL_VERSION_MISMATCH', workflow)
        self.assertIn('runner: windows-11-arm', candidate)
        self.assertIn('//config:stats_config_util_test //config:config_handler_test', offline)
        self.assertIn('Check MSI-extracted network DLL imports', offline)
        self.assertIn('Check MSI-extracted string markers', offline)

    def test_x64_toolset_activation_uses_selected_version_and_fails_closed(self):
        helper = (ROOT / 'tools/release/Select-Windows2022X64Toolchain.ps1').read_text()
        line = next(line.strip() for line in helper.splitlines()
                    if 'X64_MSVC_TOOLSET=' in line)
        code = line[len('python -c "'):-1]
        for actual in ('14.44.35207', '14.44.35207/', '14.44.35207' + chr(92)):
            with self.subTest(actual=actual), mock.patch.dict(os.environ, {'BAZEL_VC_FULL_VERSION': '14.44.35207'}, clear=True), mock.patch.dict(sys.modules, {'vs_util': vs}), mock.patch.object(vs, 'get_vs_env_vars', return_value={'VCTOOLSVERSION': actual}) as activate, mock.patch('builtins.print'), mock.patch.object(sys, 'path', sys.path.copy()):
                exec(compile(code, '<x64 workflow activation check>', 'exec'), {})
            activate.assert_called_once_with('amd64')
        for actual in ('', '14.52.37025'):
            with self.subTest(actual=actual), mock.patch.dict(os.environ, {'BAZEL_VC_FULL_VERSION': '14.44.35207'}, clear=True), mock.patch.dict(sys.modules, {'vs_util': vs}), mock.patch.object(vs, 'get_vs_env_vars', return_value={'VCTOOLSVERSION': actual}), mock.patch.object(sys, 'path', sys.path.copy()), self.assertRaises(AssertionError):
                exec(compile(code, '<x64 workflow activation check>', 'exec'), {})

    def test_rules_cc_keeps_upstream_x86_and_arm64_configurations(self):
        patch = (ROOT / 'src/bazel/rules_cc_windows_cc_configure.bzl.patch').read_text()
        self.assertIn('msvc_vars_x86 = _get_msvc_vars(repository_ctx, paths, "x86", msvc_vars_x64)', patch)
        self.assertIn('_get_clang_cl_vars(repository_ctx, paths, msvc_vars_x86, "x86")', patch)
        self.assertIn('_get_msvc_vars(repository_ctx, paths, "arm64", msvc_vars_x64)', patch)
        self.assertIn('version = "0.2.22"', (ROOT / 'src/MODULE.bazel').read_text())

    def test_native_probe_compiles_links_runs_and_rejects_failures(self):
        spec = importlib.util.spec_from_file_location('arm64_probe', ROOT / 'tools/release/verify_windows_arm64_toolchain.py')
        probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(probe)
        env = {'PROCESSOR_ARCHITECTURE': 'ARM64', 'BAZEL_VC_FULL_VERSION': '14.44.35207'}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(probe.vs_util, 'get_vs_env_vars', return_value={'VCTOOLSVERSION': '14.44.35207'}) as get_env, mock.patch.object(probe.build_installer, 'get_redist_crt_dir', return_value=Path('validated-CRT')) as redist, mock.patch.object(probe.subprocess, 'run') as run, mock.patch('builtins.print'):
            probe.verify()
            self.assertEqual(run.call_count, 16)
            self.assertEqual(redist.call_args_list, [mock.call('x64'), mock.call('arm64')])
            self.assertEqual(get_env.call_args_list, [mock.call('arm64'), mock.call('amd64_arm64'), mock.call('amd64_x86'), mock.call('amd64')])
            compiles = [call.args[0] for call in run.call_args_list[::2]]
            self.assertEqual(sum('/MT' in command for command in compiles), 4)
            self.assertEqual(sum('/MD' in command for command in compiles), 4)
            for triple, machine, count in (('aarch64', 'arm64', 4), ('i686', 'x86', 2), ('x86_64', 'x64', 2)):
                matching = [command for command in compiles if f'--target={triple}-pc-windows-msvc' in command]
                self.assertEqual(len(matching), count)
                self.assertTrue(all(f'/machine:{machine}' in command for command in matching))
            compile_call, execute_call = run.call_args_list[:2]
            self.assertIn('-fuse-ld=lld', compile_call.args[0])
            self.assertIn('--target=aarch64-pc-windows-msvc', compile_call.args[0])
            self.assertTrue(compile_call.kwargs['check'])
            self.assertTrue(execute_call.kwargs['check'])
            run.reset_mock()
            run.side_effect = probe.subprocess.CalledProcessError(1, 'clang-cl')
            with self.assertRaises(probe.subprocess.CalledProcessError):
                probe.verify()
            self.assertEqual(run.call_count, 1)
            # Both ARM64 environments can pass while the package's x86 CRT is
            # missing. That must stop preflight, not reach the lengthy MSI build.
            run.reset_mock()
            run.side_effect = [None] * 8 + [probe.subprocess.CalledProcessError(1, 'x86-clang-cl')]
            with self.assertRaises(probe.subprocess.CalledProcessError):
                probe.verify()
            self.assertEqual(run.call_count, 9)
            self.assertIn('--target=i686-pc-windows-msvc', run.call_args.args[0])
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(probe.build_installer, 'get_redist_crt_dir', side_effect=FileNotFoundError('missing installer CRT')), mock.patch.object(probe.subprocess, 'run') as run:
            with self.assertRaisesRegex(FileNotFoundError, 'missing installer CRT'):
                probe.verify()
            run.assert_not_called()
        with mock.patch.dict(os.environ, {'PROCESSOR_ARCHITECTURE': 'AMD64'}, clear=True), self.assertRaises(RuntimeError):
            probe.verify()

    def test_native_forwarder_is_built_before_expensive_qt_build(self):
        text = (ROOT / '.github/workflows/windows-release-candidate.yml').read_text()
        marker = '- name: Verify ARM64X forwarder toolchain before Qt'
        start = text.index(marker)
        end = text.index('- name: Build Qt for release')
        self.assertLess(start, end)
        step = text[start:end]
        self.assertIn("if: matrix.arch == 'arm64'", step)
        self.assertIn('bazelisk build //win32/tip:mozc_tip64x', step)
        self.assertIn('ARM64X forwarder toolchain verification failed.', step)

    def test_candidate_build_preserves_architecture_and_security_gates(self):
        text = (ROOT / '.github/workflows/windows-release-candidate.yml').read_text()
        self.assertIn('EXPECTED_HOST_ARCH', text)
        self.assertIn('check_no_network_imports.py', text)
        self.assertIn('check_no_network_strings.py', text)
        self.assertIn('runtime_lock.py check', text)
        self.assertIn('Verify-WindowsMsiCandidate.ps1', text)

if __name__ == '__main__':
    unittest.main()
