ARIDLIN  /  OFFLINE APPS

On a signed-in x64 Windows 10 or 11 PC, open Install.exe at the root of
this volume. The launcher uses .NET Framework 4.7.2 or newer. Select apps
and press Install. Leave Quiet install off to see each publisher's wizard.
Windows may ask you to approve individual installations.

Quiet install requests publisher defaults and skips installer pages. Review
the applicable terms in Licenses first. The launcher's stop button leaves
the current installer alone and skips the rest. An installer may hand off
to a child process. Exit code 0 only describes the process that was started.
Review installed apps in Windows Settings when finished.

When bundled, Rookfall and Kalwer launch without requesting elevation.
Kalwer may ask about automatic startup and require internet for downloads.

These are unmodified x64 packages. The accompanying manifest.json lists
publishers, source and license links, Microsoft WinGet records and checksums.
The original installers are verified against the hashes embedded in the
picker before launch. The picker itself is unsigned. Use a trusted copy.
Review version updates before using archived packages on an online PC.

The installer user interface was previewed on Mono. Windows installations
and UAC prompts have not been tested on a Windows machine.

MORE APPS ONLINE

Choose More Apps Online for a separate list of applications obtained through
Windows Package Manager (WinGet). An internet connection and a working WinGet
installation are required; publishers may request elevation. Select Wi-Fi to
open the Windows network flyout, or connect Ethernet. Online versions, sources
and installer availability are controlled by WinGet and their publishers.
The embedded checksums used for offline packages do not apply to these downloads.
