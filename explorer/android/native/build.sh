#!/bin/bash
# Freestanding C, no libc calls or Android sysroot needed. Use the fixed JNI ABI.
set -euo pipefail
stage=$1
headers=${JNI_INCLUDE:-$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")/include}
if [[ ! -f $headers/jni.h ]]; then headers=/usr/lib/jvm/default/include; fi
test -f "$headers/jni.h" || { echo 'Set JNI_INCLUDE to the Linux JDK include directory.'; exit 1; }
mkdir -p "$stage/include"
# OpenJDK includes stdio.h but uses no stdio declarations in the C JNI ABI.
touch "$stage/include/stdio.h"
for pair in arm64-v8a:aarch64 armeabi-v7a:armv7a x86_64:x86_64 x86:i686; do
    abi=${pair%:*}; cpu=${pair#*:}
    target=$cpu-linux-android26
    if [[ $cpu == armv7a ]]; then target=armv7a-linux-androideabi26; fi
    mkdir -p "$stage/lib/$abi"
    # Provide an import library for the two Bionic stack-protector symbols.
    # Only the DT_NEEDED entry for Android's libc is shipped, never this stub.
    printf '%s\n' '.globl __stack_chk_fail' '__stack_chk_fail:' '.data' '.globl __stack_chk_guard' '__stack_chk_guard:' |
        clang --target="$target" -fuse-ld=lld -nostdlib -shared -x assembler - \
            -Wl,-soname,libc.so -o "$stage/libc.so"
    clang --target="$target" -fuse-ld=lld -std=c11 -O2 -ffreestanding -fPIC -nostdlib -shared \
        -I"$stage/include" -I"$headers" -I"$headers/linux" -Wl,-z,max-page-size=16384 \
        -Wl,-soname,libmotions.so -o "$stage/lib/$abi/libmotions.so" native/motions.c -Wl,-z,defs "$stage/libc.so"
done
# Bionic provides the stack protector imports. No other external symbols.
for image in "$stage"/lib/*/libmotions.so; do
    if llvm-readelf --dyn-syms "$image" | awk '$7=="UND" && $8!="" {print $8}' | grep -vE '^__stack_chk_(guard|fail)$'; then
        exit 1
    fi
done
