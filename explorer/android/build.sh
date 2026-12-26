#!/bin/bash
# SDK build tools, Linux JDK headers and LLVM. Set ANDROID_SDK_ROOT and pass an output directory.
set -euo pipefail
out=$(realpath -m "$1")
cd "$(dirname "$0")"
sdk=${ANDROID_SDK_ROOT:?Set ANDROID_SDK_ROOT}
tools="$sdk/build-tools/35.0.0"
jar="$sdk/platforms/android-35/android.jar"
mkdir -p "$out"
stage=$(mktemp -d "$out/android-build.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage"/{classes,assets}
cp ../../art/{*.ttf,*OFL.txt} "$stage/assets/"
bash native/build.sh "$stage"
cp native/motions.c native/NEOVIM-LICENSE.txt Modal.java "$stage/assets/"
"$tools/aapt2" compile --dir res -o "$stage/res.zip"
"$tools/aapt2" link -I "$jar" --manifest AndroidManifest.xml -A "$stage/assets" -o "$stage/app.apk" "$stage/res.zip"
javac --release 11 -encoding UTF-8 -classpath "$jar" -d "$stage/classes" Files.java Updates.java Press.java Shared.java TextDesk.java Modal.java Code.java Previews.java PickList.java
"$tools/d8" --min-api 26 --lib "$jar" --output "$stage" "$stage"/classes/pl/aridlin/files/*.class
(cd "$stage"; zip -qr app.apk classes.dex lib)
"$tools/zipalign" -f 4 "$stage/app.apk" "$stage/aligned.apk"
key="${ANDROID_USER_HOME:-$HOME/.android}/aridlin-files-debug.jks"
if [[ ! -e "$key" ]]; then
  mkdir -p "$(dirname "$key")"
  keytool -genkeypair -keystore "$key" -storepass android -keypass android -alias files -keyalg RSA -keysize 2048 -validity 3650 -dname "CN=Aridlin Files Test"
fi
apk="$out/Aridlin-Files-Android.apk"
"$tools/apksigner" sign --ks "$key" --ks-pass pass:android --out "$apk" "$stage/aligned.apk"
"$tools/apksigner" verify "$apk"
