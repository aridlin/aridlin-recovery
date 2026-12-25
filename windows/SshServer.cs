using System;
using System.Collections.Generic;
using System.Management;
using System.Threading;

// Only the existing OpenSSH Server service on this Windows installation.
internal static class SshServer
{
    const string ServicePath = "Win32_Service.Name=\"sshd\"";

    internal sealed class Status
    {
        internal static readonly Status Missing = new Status();
        internal readonly string State, StartMode;
        internal bool Installed => this != Missing;
        internal bool Running => State == "Running";
        internal bool Disabled => State == "Stopped" && StartMode == "Disabled";
        internal bool CanDisable => Installed && !Disabled;

        private Status() { State = "Not installed"; StartMode = ""; }

        internal Status(string state, string startMode)
        {
            if (string.IsNullOrWhiteSpace(state) || state == "Unknown" ||
                (startMode != "Auto" && startMode != "Manual" && startMode != "Disabled"))
                throw new InvalidOperationException("Windows could not confirm the OpenSSH service state.");
            State = state;
            StartMode = startMode;
        }
    }

    internal static Status Read()
    {
        using (var service = new ManagementObject(ServicePath)) {
            try { service.Get(); }
            catch (ManagementException ex) when (ex.ErrorCode == ManagementStatus.NotFound) {
                return Status.Missing;
            }
            return new Status((string)service["State"], (string)service["StartMode"]);
        }
    }

    static void Invoke(string method, params object[] args)
    {
        using (var service = new ManagementObject(ServicePath)) {
            uint result = (uint)service.InvokeMethod(method, args);
            if (result == 2) throw new InvalidOperationException("Access denied.");
            if (result != 0) throw new InvalidOperationException("Windows returned service code " + result + ".");
        }
    }

    internal static Status Disable()
    {
        return DisableAndVerify(Read, () => Invoke("ChangeStartMode", "Disabled"),
                                () => Invoke("StopService"), () => Thread.Sleep(250));
    }

    internal static Status DisableAndVerify(Func<Status> read, Action disableStartup, Action stop, Action wait)
    {
        var status = read();
        if (!status.Installed) throw new InvalidOperationException("Windows OpenSSH Server is not installed.");
        if (status.Disabled) return status;

        // Block restarts first. Still try to stop the server if the policy change fails.
        var errors = new List<string>();
        if (status.StartMode != "Disabled") {
            try { disableStartup(); }
            catch (Exception ex) { errors.Add("Could not disable startup. " + ex.Message); }
            status = read();
        }

        // StopService is asynchronous. Let pending transitions settle and check both settings.
        bool requested = false;
        for (int i = 0; i < 40 && status.Installed && status.State != "Stopped"; ++i) {
            if (!requested && !status.State.EndsWith(" Pending", StringComparison.Ordinal)) {
                try { stop(); }
                catch (Exception ex) {
                    errors.Add("Could not stop the server. " + ex.Message);
                    status = read();
                    break;
                }
                requested = true;
            }
            wait();
            status = read();
        }
        if (status.Disabled) return status;
        errors.Add(status.Installed
            ? "OpenSSH is " + status.State + ". Startup is " + status.StartMode + "."
            : "The OpenSSH service disappeared during verification.");
        throw new InvalidOperationException(string.Join(" ", errors));
    }
}
