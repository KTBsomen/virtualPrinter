#!/usr/bin/env python3
"""
Virtual Printer System Installer
Cross-platform installation script for setting up the virtual printer driver
"""

import os
import sys
import platform
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
import json

from windows_printer_backend import WindowsPrinters

class VirtualPrinterInstaller:
    def __init__(self):
        self.system = platform.system().lower()
        self.is_admin = self.check_admin_rights()
        self.install_dir = self.get_install_directory()
        
    def check_admin_rights(self):
        """Check if running with administrator privileges"""
        try:
            if self.system == "windows":
                import ctypes
                return ctypes.windll.shell32.IsUserAnAdmin()
            else:
                return os.geteuid() == 0
        except:
            return False
    
    def get_install_directory(self):
        """Get installation directory based on platform"""
        if self.system == "windows":
            return Path(os.environ.get("PROGRAMFILES", "C:\\Program Files")) / "Virtual Printer System"
        else:
            return Path("/opt/virtual-printer-system")
    
    def install_dependencies(self):
        """Install required Python dependencies"""
        print("Installing Python dependencies...")
        
        dependencies = [
            "requests",
            "tkinter",  # Usually built-in
            "pathlib",  # Usually built-in
            "json",     # Usually built-in
        ]
        
        optional_deps = [
            "pywin32",      # Windows only
            "python-escpos", # Thermal printing
            "reportlab",    # PDF generation
            "pycups",       # Linux/macOS CUPS integration
        ]
        
        for dep in dependencies:
            try:
                __import__(dep.replace("-", "_"))
                print(f"✓ {dep} already installed")
            except ImportError:
                print(f"Installing {dep}...")
                subprocess.check_call([sys.executable, "-m", "pip", "install", dep])
        
        print("\nOptional dependencies (recommended):")
        for dep in optional_deps:
            try:
                __import__(dep.replace("-", "_"))
                print(f"✓ {dep} already installed")
            except ImportError:
                print(f"⚠ {dep} not installed (optional)")
                response = input(f"Install {dep}? (y/n): ").lower().strip()
                if response == 'y':
                    try:
                        subprocess.check_call([sys.executable, "-m", "pip", "install", dep])
                        print(f"✓ {dep} installed successfully")
                    except subprocess.CalledProcessError:
                        print(f"✗ Failed to install {dep}")
    
    def setup_windows(self):
        """Setup virtual printer on Windows"""
        print("Setting up Virtual Printer for Windows...")
        
        if not self.is_admin:
            print("⚠ Administrator privileges required for Windows installation")
            print("Please run this installer as Administrator")
            return False
        
        try:
            # Create installation directory
            self.install_dir.mkdir(parents=True, exist_ok=True)
            
            # Copy main application files
            script_dir = Path(__file__).parent
            main_file = script_dir / "virtual_printer_main.py"
            if main_file.exists():
                shutil.copy2(main_file, self.install_dir / "virtual_printer_main.py")
            
            # Create Windows service wrapper
            self.create_windows_service()
            
            # Install virtual printer driver
            self.install_windows_printer()
            
            # Create desktop shortcut
            self.create_desktop_shortcut()
            
            print("✓ Windows installation completed successfully")
            print(f"Installation directory: {self.install_dir}")
            print("The Virtual Printer System has been installed as a Windows service")
            print("You can start it from the desktop shortcut or Services panel")
            
            return True
            
        except Exception as e:
            print(f"✗ Windows installation failed: {e}")
            return False
    
    def setup_linux(self):
        """Setup virtual printer on Linux"""
        print("Setting up Virtual Printer for Linux...")
        
        if not self.is_admin:
            print("⚠ Root privileges required for Linux installation")
            print("Please run with sudo: sudo python3 install.py")
            return False
        
        try:
            # Install CUPS if not present
            if not self.check_cups_installed():
                print("Installing CUPS...")
                if shutil.which("apt-get"):
                    subprocess.run(["apt-get", "update"], check=True)
                    subprocess.run(["apt-get", "install", "-y", "cups", "cups-dev"], check=True)
                elif shutil.which("yum"):
                    subprocess.run(["yum", "install", "-y", "cups", "cups-devel"], check=True)
                elif shutil.which("pacman"):
                    subprocess.run(["pacman", "-S", "--noconfirm", "cups"], check=True)
                else:
                    print("Please install CUPS manually for your distribution")
                    return False
            
            # Create installation directory
            self.install_dir.mkdir(parents=True, exist_ok=True)
            
            # Copy application files
            script_dir = Path(__file__).parent
            main_file = script_dir / "virtual_printer_main.py"
            backend_file = script_dir / "virtual_printer_backend.py"
            ppd_file = script_dir / "virtual_printer.ppd"
            
            if main_file.exists():
                shutil.copy2(main_file, self.install_dir / "virtual_printer_main.py")
            
            # Install CUPS backend
            backend_dir = Path("/usr/lib/cups/backend")
            backend_dir.mkdir(parents=True, exist_ok=True)
            
            if backend_file.exists():
                shutil.copy2(backend_file, backend_dir / "virtualprinter")
                os.chmod(backend_dir / "virtualprinter", 0o755)
                os.chown(backend_dir / "virtualprinter", 0, 0)  # root:root
            
            # Install PPD file
            ppd_dir = Path("/usr/share/cups/model")
            ppd_dir.mkdir(parents=True, exist_ok=True)
            
            if ppd_file.exists():
                shutil.copy2(ppd_file, ppd_dir / "virtual_printer.ppd")
                os.chmod(ppd_dir / "virtual_printer.ppd", 0o644)
            
            # Add virtual printer to CUPS
            subprocess.run([
                "lpadmin", "-p", "Virtual-Printer-System", "-E",
                "-v", "virtualprinter://", "-m", "virtual_printer.ppd",
                "-L", "Virtual Printer for Template Processing"
            ], check=True)
            
            # Create systemd service
            self.create_systemd_service()
            
            # Restart CUPS
            subprocess.run(["systemctl", "restart", "cups"], check=True)
            
            # Create desktop entry
            self.create_linux_desktop_entry()
            
            print("✓ Linux installation completed successfully")
            print("Virtual Printer 'Virtual-Printer-System' has been added to CUPS")
            print("Start the service with: systemctl start virtual-printer")
            
            return True
            
        except Exception as e:
            print(f"✗ Linux installation failed: {e}")
            return False
    
    def setup_macos(self):
        """Setup virtual printer on macOS"""
        print("Setting up Virtual Printer for macOS...")
        
        if not self.is_admin:
            print("⚠ Administrator privileges required for macOS installation")
            print("Please run with sudo: sudo python3 install.py")
            return False
        
        try:
            # Create installation directory
            self.install_dir.mkdir(parents=True, exist_ok=True)
            
            # Copy application files
            script_dir = Path(__file__).parent
            main_file = script_dir / "virtual_printer_main.py"
            backend_file = script_dir / "virtual_printer_backend.py"
            ppd_file = script_dir / "virtual_printer.ppd"
            
            if main_file.exists():
                shutil.copy2(main_file, self.install_dir / "virtual_printer_main.py")
            
            # Install CUPS backend (macOS path)
            backend_dir = Path("/usr/libexec/cups/backend")
            backend_dir.mkdir(parents=True, exist_ok=True)
            
            if backend_file.exists():
                shutil.copy2(backend_file, backend_dir / "virtualprinter")
                os.chmod(backend_dir / "virtualprinter", 0o755)
                shutil.chown(backend_dir / "virtualprinter", "root", "wheel")
            
            # Install PPD file
            ppd_dir = Path("/usr/share/cups/model")
            ppd_dir.mkdir(parents=True, exist_ok=True)
            
            if ppd_file.exists():
                shutil.copy2(ppd_file, ppd_dir / "virtual_printer.ppd")
                os.chmod(ppd_dir / "virtual_printer.ppd", 0o644)
            
            # Add virtual printer to CUPS
            subprocess.run([
                "lpadmin", "-p", "Virtual-Printer-System", "-E",
                "-v", "virtualprinter://", "-m", "virtual_printer.ppd",
                "-L", "Virtual Printer for Template Processing"
            ], check=True)
            
            # Create Launch Daemon
            self.create_macos_launch_daemon()
            
            # Restart CUPS
            subprocess.run(["launchctl", "unload", 
                          "/System/Library/LaunchDaemons/org.cups.cupsd.plist"], check=False)
            subprocess.run(["launchctl", "load", 
                          "/System/Library/LaunchDaemons/org.cups.cupsd.plist"], check=True)
            
            print("✓ macOS installation completed successfully")
            print("Virtual Printer 'Virtual-Printer-System' has been added")
            print("Load the service with: launchctl load /Library/LaunchDaemons/com.virtualprinter.plist")
            
            return True
            
        except Exception as e:
            print(f"✗ macOS installation failed: {e}")
            return False
    
    def check_cups_installed(self):
        """Check if CUPS is installed"""
        return shutil.which("cupsd") is not None
    
    def create_windows_service(self):
        """Create Windows service wrapper"""
        service_script = f'''
import sys
import os
sys.path.insert(0, r"{self.install_dir}")

import servicemanager
import win32service
import win32serviceutil
import win32api
import win32con
import win32event
import win32evtlogutil
from virtual_printer_main import VirtualPrinterService, ConfigManager

class VirtualPrinterWindowsService(win32serviceutil.ServiceFramework):
    _svc_name_ = "VirtualPrinterService"
    _svc_display_name_ = "Virtual Printer System Service"
    _svc_description_ = "Virtual Printer middleware for template-based printing"

    def __init__(self, args):
        win32serviceutil.ServiceFramework.__init__(self, args)
        self.hWaitStop = win32event.CreateEvent(None, 0, 0, None)
        self.service = None

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        win32event.SetEvent(self.hWaitStop)
        if self.service:
            self.service.stop()

    def SvcDoRun(self):
        servicemanager.LogMsg(servicemanager.EVENTLOG_INFORMATION_TYPE,
                            servicemanager.PYS_SERVICE_STARTED,
                            (self._svc_name_, ''))
        
        try:
            config_manager = ConfigManager()
            self.service = VirtualPrinterService(config_manager)
            self.service.start()
            
            win32event.WaitForSingleObject(self.hWaitStop, win32event.INFINITE)
        except Exception as e:
            servicemanager.LogErrorMsg(f"Service error: {{e}}")

if __name__ == '__main__':
    win32serviceutil.HandleCommandLine(VirtualPrinterWindowsService)
'''
        
        service_file = self.install_dir / "virtual_printer_service.py"
        with open(service_file, 'w') as f:
            f.write(service_script)
    
    def create_desktop_shortcut(self):
        """Create desktop shortcut on Windows"""
        try:
            import win32com.client
            
            desktop = Path.home() / "Desktop"
            shortcut_path = desktop / "Virtual Printer System.lnk"
            
            shell = win32com.client.Dispatch("WScript.Shell")
            shortcut = shell.CreateShortCut(str(shortcut_path))
            shortcut.Targetpath = sys.executable
            shortcut.Arguments = f'"{self.install_dir / "virtual_printer_main.py"}"'
            shortcut.WorkingDirectory = str(self.install_dir)
            shortcut.IconLocation = sys.executable
            shortcut.save()
            
        except ImportError:
            print("Could not create desktop shortcut (pywin32 not available)")
    
    def create_systemd_service(self):
        """Create systemd service for Linux"""
        service_content = f'''[Unit]
Description=Virtual Printer System Service
After=network.target cups.service
Requires=cups.service

[Service]
Type=simple
User=root
WorkingDirectory={self.install_dir}
ExecStart={sys.executable} {self.install_dir}/virtual_printer_main.py --service
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
'''
        
        service_file = Path("/etc/systemd/system/virtual-printer.service")
        with open(service_file, 'w') as f:
            f.write(service_content)
        
        # Enable service
        subprocess.run(["systemctl", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "enable", "virtual-printer"], check=True)
    
    def create_linux_desktop_entry(self):
        """Create desktop entry for Linux"""
        desktop_entry = f'''[Desktop Entry]
Version=1.0
Type=Application
Name=Virtual Printer System
Comment=Virtual Printer middleware for template-based printing
Exec={sys.executable} {self.install_dir}/virtual_printer_main.py
Icon=printer
Terminal=false
Categories=Office;Utility;
'''
        
        desktop_dir = Path("/usr/share/applications")
        desktop_dir.mkdir(parents=True, exist_ok=True)
        
        with open(desktop_dir / "virtual-printer-system.desktop", 'w') as f:
            f.write(desktop_entry)
    
    def create_macos_launch_daemon(self):
        """Create Launch Daemon for macOS"""
        plist_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.virtualprinter.service</string>
    <key>ProgramArguments</key>
    <array>
        <string>{sys.executable}</string>
        <string>{self.install_dir}/virtual_printer_main.py</string>
        <string>--service</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{self.install_dir}</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/var/log/virtual-printer.log</string>
    <key>StandardErrorPath</key>
    <string>/var/log/virtual-printer.log</string>
</dict>
</plist>
'''
        
        plist_file = Path("/Library/LaunchDaemons/com.virtualprinter.plist")
        with open(plist_file, 'w') as f:
            f.write(plist_content)
        
        os.chmod(plist_file, 0o644)
        shutil.chown(plist_file, "root", "wheel")
    def install_windows_printer(self):
        """Install virtual printer driver on Windows (bound to TCP/IP port 127.0.0.1:9100)"""
        try:
            port_name = 9100
            printer_name = "Windows template printer"

            windows_printers = WindowsPrinters()
            windows_printers.addPrinter(printer_name, "127.0.0.1", port_name)
            print(f"✓ Virtual Printer installed as '{printer_name}' on port {port_name}")

        except Exception as e:
            print(f"✗ Could not install Windows printer automatically: {e}")
            print("⚠ Please add the printer manually from Control Panel.")


    def uninstall(self):
        """Uninstall the virtual printer system"""
        print(f"Uninstalling Virtual Printer System from {self.system}...")
        
        if not self.is_admin:
            print("⚠ Administrator/root privileges required for uninstallation")
            return False
        
        try:
            if self.system == "windows":
                self.uninstall_windows()
            elif self.system == "linux":
                self.uninstall_linux()
            elif self.system == "darwin":  # macOS
                self.uninstall_macos()
            
            # Remove installation directory
            if self.install_dir.exists():
                shutil.rmtree(self.install_dir)
                print(f"✓ Removed installation directory: {self.install_dir}")
            
            print("✓ Virtual Printer System uninstalled successfully")
            return True
            
        except Exception as e:
            print(f"✗ Uninstallation failed: {e}")
            return False
    
    def uninstall_windows(self):
        """Uninstall Windows components"""
        try:
            import win32print
            import win32service
            
            # Stop and remove service
            try:
                win32service.ControlService(
                    win32service.OpenService(
                        win32service.OpenSCManager(None, None, win32service.SC_MANAGER_ALL_ACCESS),
                        "VirtualPrinterService",
                        win32service.SERVICE_ALL_ACCESS
                    ),
                    win32service.SERVICE_CONTROL_STOP
                )
            except:
                pass
            
            # Remove printer
            try:
                win32print.DeletePrinter(win32print.OpenPrinter("Virtual Printer System"))
            except:
                pass
            
            # Remove desktop shortcut
            shortcut_path = Path.home() / "Desktop" / "Virtual Printer System.lnk"
            if shortcut_path.exists():
                shortcut_path.unlink()
            
        except ImportError:
            print("pywin32 not available, manual cleanup may be required")
    
    def uninstall_linux(self):
        """Uninstall Linux components"""
        # Stop and disable service
        subprocess.run(["systemctl", "stop", "virtual-printer"], check=False)
        subprocess.run(["systemctl", "disable", "virtual-printer"], check=False)
        
        # Remove systemd service
        service_file = Path("/etc/systemd/system/virtual-printer.service")
        if service_file.exists():
            service_file.unlink()
        
        subprocess.run(["systemctl", "daemon-reload"], check=False)
        
        # Remove CUPS printer
        subprocess.run(["lpadmin", "-x", "Virtual-Printer-System"], check=False)
        
        # Remove CUPS backend and PPD
        backend_file = Path("/usr/lib/cups/backend/virtualprinter")
        if backend_file.exists():
            backend_file.unlink()
        
        ppd_file = Path("/usr/share/cups/model/virtual_printer.ppd")
        if ppd_file.exists():
            ppd_file.unlink()
        
        # Remove desktop entry
        desktop_file = Path("/usr/share/applications/virtual-printer-system.desktop")
        if desktop_file.exists():
            desktop_file.unlink()
        
        # Restart CUPS
        subprocess.run(["systemctl", "restart", "cups"], check=False)
    
    def uninstall_macos(self):
        """Uninstall macOS components"""
        # Unload launch daemon
        subprocess.run([
            "launchctl", "unload", "/Library/LaunchDaemons/com.virtualprinter.plist"
        ], check=False)
        
        # Remove launch daemon
        plist_file = Path("/Library/LaunchDaemons/com.virtualprinter.plist")
        if plist_file.exists():
            plist_file.unlink()
        
        # Remove CUPS printer
        subprocess.run(["lpadmin", "-x", "Virtual-Printer-System"], check=False)
        
        # Remove CUPS backend and PPD
        backend_file = Path("/usr/libexec/cups/backend/virtualprinter")
        if backend_file.exists():
            backend_file.unlink()
        
        ppd_file = Path("/usr/share/cups/model/virtual_printer.ppd")
        if ppd_file.exists():
            ppd_file.unlink()
        
        # Restart CUPS
        subprocess.run(["launchctl", "unload", 
                      "/System/Library/LaunchDaemons/org.cups.cupsd.plist"], check=False)
        subprocess.run(["launchctl", "load", 
                      "/System/Library/LaunchDaemons/org.cups.cupsd.plist"], check=False)


def main():
    """Main installer function"""
    installer = VirtualPrinterInstaller()
    
    print("Virtual Printer System Installer")
    print("=" * 40)
    print(f"Platform: {installer.system.title()}")
    print(f"Admin rights: {'Yes' if installer.is_admin else 'No'}")
    print(f"Install directory: {installer.install_dir}")
    print()
    
    if len(sys.argv) > 1 and sys.argv[1] == "--uninstall":
        if input("Are you sure you want to uninstall Virtual Printer System? (y/N): ").lower() == 'y':
            installer.uninstall()
        return
    
    print("Installation options:")
    print("1. Full installation (recommended)")
    print("2. Install dependencies only")
    print("3. Platform-specific setup only")
    print("4. Uninstall")
    print("5. Exit")
    
    choice = input("\nSelect option (1-5): ").strip()
    
    if choice == '1':
        # Full installation
        print("\nStarting full installation...")
        installer.install_dependencies()
        
        if installer.system == "windows":
            success = installer.setup_windows()
        elif installer.system == "linux":
            success = installer.setup_linux()
        elif installer.system == "darwin":
            success = installer.setup_macos()
        else:
            print(f"Unsupported platform: {installer.system}")
            success = False
        
        if success:
            print("\n✓ Installation completed successfully!")
            print("\nNext steps:")
            print("1. Start the Virtual Printer System application")
            print("2. Configure your API settings and templates")
            print("3. Add and configure printers")
            print("4. Test printing from any application")
        else:
            print("\n✗ Installation failed. Please check the error messages above.")
    
    elif choice == '2':
        installer.install_dependencies()
    
    elif choice == '3':
        if installer.system == "windows":
            installer.setup_windows()
        elif installer.system == "linux":
            installer.setup_linux()
        elif installer.system == "darwin":
            installer.setup_macos()
    
    elif choice == '4':
        if input("Are you sure you want to uninstall? (y/N): ").lower() == 'y':
            installer.uninstall()
    
    elif choice == '5':
        print("Installation cancelled.")
    
    else:
        print("Invalid choice.")


if __name__ == "__main__":
    main()
