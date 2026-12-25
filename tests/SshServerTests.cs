using System;
using Status = SshServer.Status;

// No service manager access. Drive the same verification loop as the companion.
internal static class SshServerTests
{
    static void Check(bool value)
    {
        if (!value) throw new Exception("Unexpected OpenSSH state or action.");
    }

    static void Fails(Action run, string expected)
    {
        try { run(); }
        catch (InvalidOperationException ex) {
            if (ex.Message.Contains(expected)) return;
            throw;
        }
        throw new Exception("Expected a failure containing " + expected);
    }

    static void Unexpected() { throw new Exception("Unexpected service action."); }

    static void Main()
    {
        Check(!Status.Missing.Installed && !Status.Missing.CanDisable && !Status.Missing.Disabled);
        Fails(() => SshServer.DisableAndVerify(() => Status.Missing, Unexpected, Unexpected, Unexpected),
              "not installed");
        Fails(() => new Status("Unknown", "Auto"), "could not confirm");
        Fails(() => new Status("Stopped", null), "could not confirm");
        var off = new Status("Stopped", "Disabled");
        Check(SshServer.DisableAndVerify(() => off, Unexpected, Unexpected, Unexpected).Disabled);

        var current = new Status("Stopped", "Manual");
        Check(current.CanDisable && !current.Running);
        Check(SshServer.DisableAndVerify(() => current, () => current = off, Unexpected, Unexpected).Disabled);

        current = new Status("Running", "Auto");
        Check(current.Running && current.CanDisable);
        string events = "";
        var result = SshServer.DisableAndVerify(() => current,
            () => { events += "D"; current = new Status("Running", "Disabled"); },
            () => { events += "S"; current = new Status("Stop Pending", "Disabled"); },
            () => { events += "W"; if (events.EndsWith("WW")) current = off; });
        Check(result.Disabled && events == "DSWW");

        current = new Status("Start Pending", "Disabled");
        Check(SshServer.DisableAndVerify(() => current, Unexpected,
            () => current = off, () => { if (!current.Disabled) current = new Status("Running", "Disabled"); }).Disabled);

        current = new Status("Running", "Disabled");
        Check(current.CanDisable);
        Fails(() => SshServer.DisableAndVerify(() => current, Unexpected, () => {
            throw new InvalidOperationException("Access denied.");
        }, Unexpected), "Could not stop the server. Access denied.");

        current = new Status("Running", "Auto");
        Fails(() => SshServer.DisableAndVerify(() => current, () => {
            throw new InvalidOperationException("Policy denied.");
        }, () => current = new Status("Stopped", "Auto"), () => {}), "Could not disable startup. Policy denied.");
        Check(current.State == "Stopped" && !current.Disabled);
        // A successful method return alone is insufficient if startup did not actually change.
        Fails(() => SshServer.DisableAndVerify(() => current, () => {}, Unexpected, Unexpected),
              "Startup is Auto");

        int waits = 0;
        Fails(() => SshServer.DisableAndVerify(() => new Status("Stop Pending", "Disabled"),
            Unexpected, Unexpected, () => ++waits), "Stop Pending");
        Check(waits == 40);
        Fails(() => SshServer.DisableAndVerify(() => current, () => current = Status.Missing,
            Unexpected, Unexpected), "disappeared");
    }
}
