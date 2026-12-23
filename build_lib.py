"""Build the C libraries of the Python package into mlcodec_auto/_lib/:
  fdli      (src_c/fdli.c)    the integer coder; whole-number arithmetic only, so every compiler writes and reads the
                              same bytes
  fdlr      (src_c/fdlr.c)    the whole-number front end; floating point, plain IEEE operations in a fixed order with
                              -ffp-contract=off and no fast-math (no fused multiply-add anywhere), so a rule written on
                              one machine rebuilds the same floats on every other
  fdlw      (src_c/fdlj.cpp, which includes fdlw.c)   the screen and the judge of the law search, C++17; nothing is stored from it
  fdlw2     the same for AVX2 and FMA, on x86-64 only; the program asks the processor before it takes it
Compilers tried, in order: clang (it produces the fastest decoder for this code), then cc / gcc, then zig (pip install ziglang).
On Windows only zig is tried (the code uses GCC/Clang builtins, not MSVC).
Copyright (c) 2026 Sofia Budman. PolyForm Noncommercial 1.0.0; any commercial use needs a written licence (LICENSE.md).
"""
import os
import platform
import shlex
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
outdir = os.path.join(here, 'mlcodec_auto', '_lib')
os.makedirs(outdir, exist_ok=True)
for old in os.listdir(outdir):                      # keep only the libraries themselves in the package
    os.remove(os.path.join(outdir, old))


def libname(base):
    return {'win32': base + '.dll', 'darwin': 'lib' + base + '.dylib'}.get(sys.platform, 'lib' + base + '.so')


zig = [sys.executable, '-m', 'ziglang', 'cc']
arch = shlex.split(os.environ.get('ARCHFLAGS', '')) if sys.platform == 'darwin' else []
if sys.platform == 'darwin':
    compilers = [['clang'] + arch, ['cc'] + arch, zig]
elif sys.platform == 'win32':
    compilers = [zig]
else:
    compilers = [['clang'], ['cc'], ['gcc'], zig]


def build(src, base, opt, must=True):
    plus = src.endswith('.cpp'); swap = {'clang': 'clang++', 'cc': 'c++', 'gcc': 'g++'}
    out = os.path.join(outdir, libname(base))
    flags = ['-shared', '-fvisibility=hidden'] + opt + ['-o', out, os.path.join(here, 'src_c', src)]
    if sys.platform != 'win32':
        flags = ['-fPIC', '-pthread'] + flags
    for cc in compilers:
        if plus:
            cc = [swap.get(cc[0], cc[0])] + [{'cc': 'c++'}.get(x, x) for x in cc[1:]]
        try:
            r = subprocess.run(cc + (['-mcpu=' + PLAIN + ('+avx2+fma' if '-mavx2' in opt else '')] if 'ziglang' in cc else []) + [f for f in flags if 'ziglang' not in cc or f not in ('-mavx2', '-mfma')], capture_output=True, text=True)
        except OSError:
            continue
        if r.returncode == 0 and os.path.exists(out):
            print('built', out, 'with', ' '.join(cc))
            return libname(base)
        print('compiler', ' '.join(cc), 'failed on', src + ':', (r.stderr or '')[:300])
    if not must:
        return None
    sys.exit('no working C compiler found for %s (try: pip install ziglang)' % src)


# zig builds for the machine it runs on unless it is told not to: a wheel must run on every one
PLAIN = {'x86_64': 'x86_64', 'amd64': 'x86_64'}.get(platform.machine().lower(), 'baseline')
LAW = ['-O3', '-std=c++17', '-fopenmp-simd'] + (['-static-libstdc++', '-static-libgcc'] if sys.platform.startswith('linux') else [])
keep = {build('fdli.c', 'fdli', ['-O3']),
        build('fdlr.c', 'fdlr', ['-O2', '-ffp-contract=off', '-fno-fast-math']),
        build('fdlj.cpp', 'fdlw', LAW)}
if platform.machine().lower() in ('x86_64', 'amd64') and 'arm64' not in ' '.join(arch):
    keep.add(build('fdlj.cpp', 'fdlw2', LAW + ['-mavx2', '-mfma'], must=False))
for extra in os.listdir(outdir):                    # zig on Windows also writes .lib / .pdb
    if extra not in keep:
        os.remove(os.path.join(outdir, extra))
