using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading.Tasks;

internal sealed class Package {
    public readonly string Name, Detail, Version, PathName, Hash;
    public readonly long Size;
    public Package(string[] row) {
        Name=row[0]; Detail=row[1]; Version=row[2]; Size=long.Parse(row[3]); Hash=row[4];
        PathName=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,row[5].Replace('/',Path.DirectorySeparatorChar));
    }

    public static List<Package> Catalog() {
        var list=new List<Package>();
        using(var reader=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("catalog.tsv"))) {
            string s;
            while((s=reader.ReadLine())!=null) list.Add(new Package(s.Split('\t')));
        }
        return list;
    }

    // Keep an open read-only handle that denies writers and renames through process start.
    public FileStream CheckedFile() {
        var f = new FileStream(PathName,FileMode.Open,FileAccess.Read,FileShare.Read);
        try {
            using(var sha=SHA256.Create()) {
                if(f.Length!=Size || BitConverter.ToString(sha.ComputeHash(f)).Replace("-","").ToLowerInvariant()!=Hash)
                    throw new InvalidDataException("This file did not match the original SHA-256. Restore it from the recovery image.");
            }
            return f;
        } catch { f.Dispose(); throw; }
    }
}

internal static class Runner {
    internal static async Task<int> Launch(Package app, bool quiet, bool portable) {
        using(await Task.Run(()=>app.CheckedFile())) {
            var info=new ProcessStartInfo(app.PathName) {
                WorkingDirectory=Path.GetDirectoryName(app.PathName), UseShellExecute=!portable
            };
            if(portable) {
                if(app.Name=="Rookfall") {
                    info.EnvironmentVariables["ROOKFALL_DISABLE_UPDATES"]="1";
                    info.Arguments="--frame-log NUL";
                }
            } else if(quiet) {
                if(app.Name!="SumatraPDF") info.Verb="runas";
                switch(app.Name) {
                    case "SumatraPDF": info.Arguments="-install -s"; break;
                    case "Firefox": info.Arguments="/S /PreventRebootRequired=true"; break;
                    case "VLC": case "7-Zip": case "Everything": case "Notepad++":
                        info.Arguments="/S"; break;
                    default: throw new InvalidOperationException("No quiet mode for this installer.");
                }
            }
            using(var proc=Process.Start(info)) {
                if(proc==null) throw new InvalidOperationException("Could not track the installer.");
                if(portable) return 0;
                await Task.Run(()=>proc.WaitForExit());
                return proc.ExitCode;
            }
        }
    }
}
