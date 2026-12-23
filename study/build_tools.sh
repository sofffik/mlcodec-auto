#!/usr/bin/env bash
# command-line baselines: OpenZL, ALP, ndzip. Built for x86-64-v3 so that one build runs on every runner CPU.
W=${WORK:?}; mkdir -p "$W"; cd "$W"; [ "$(id -u)" = 0 ] && SUDO= || SUDO=sudo; F="-O3 -march=x86-64-v3"
$SUDO apt-get -qq update; $SUDO apt-get -qq install -y clang clang-tidy libomp-dev cmake libboost-program-options-dev libboost-thread-dev libboost-dev > apt.log 2>&1
( git clone -q --depth 1 -b release https://github.com/facebook/openzl.git ozl && cd ozl && make zli -j2 > build.log 2>&1; echo "openzl exit $? $(git rev-parse --short HEAD) $(git log -1 --format=%cd --date=short)" ) &
( git clone -q --depth 1 https://github.com/cwida/ALP.git alp && cd alp && CC=clang CXX=clang++ cmake -B build -DCMAKE_BUILD_TYPE=Release -DALP_BUILD_BENCHMARKING=ON -DCMAKE_CXX_FLAGS="$F" > cm.log 2>&1; cmake --build build -j2 --target bench_your_dataset > build.log 2>&1; echo "alp exit $? $(git rev-parse --short HEAD) $(git log -1 --format=%cd --date=short)"; tail -n 4 cm.log; tail -n 4 build.log ) &
( git clone -q --depth 1 https://github.com/celerity/ndzip.git ndzip && cd ndzip && CC=clang CXX=clang++ cmake -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS="$F" > cm.log 2>&1; cmake --build build -j2 > build.log 2>&1; echo "ndzip exit $? $(git rev-parse --short HEAD) $(git log -1 --format=%cd --date=short)"; tail -n 4 cm.log; tail -n 4 build.log ) &
wait
ls -la ozl/zli ndzip/build/compress $(find alp/build -name bench_your_dataset -type f)
./ozl/zli list-profiles; ./ozl/zli train --help | head -40
