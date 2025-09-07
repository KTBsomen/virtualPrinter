#!/usr/bin/env python3
"""
Virtual Printer System - Startup Script
Quick setup and launcher for the Virtual Printer System
"""

import os
import sys
import subprocess
import platform
import time
from pathlib import Path

def check_python_version():
    """Check if Python version is compatible"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 6):
        print("❌ Python 3.6 or higher is required")
        print(f"   Current version: {version.major}.{version.minor}.{version.micro}")
        return False
    
    print(f"✅ Python {version.major}.{version.minor}.{version.micro} - Compatible")
    return True

def check_dependencies():
    """Check if required dependencies are available"""
    print("\nChecking dependencies...")
    
    required_modules = [
        ('tkinter', 'GUI framework'),
        ('json', 'JSON processing'),
        ('requests', 'HTTP client'),
        ('threading', 'Multi-threading'),
        ('pathlib', 'Path handling'),
    ]
    
    optional_modules = [
        ('win32print', 'Windows printing (Windows only)'),
        ('escpos', 'Thermal printing'),
        ('reportlab', 'PDF generation'),
        ('pycups', 'CUPS integration (Linux/macOS)'),
    ]
    
    missing_required = []
    missing_optional = []
    
    for module, description in required_modules:
        try:
            __import__(module)
            print(f"✅ {module} - {description}")
        except ImportError:
            print(f"❌ {module} - {description}")
            missing_required.append(module)
    
    for module, description in optional_modules:
        try:
            __import__(module)
            print(f"✅ {module} - {description}")
        except ImportError:
            print(f"⚠️  {module} - {description} (optional)")
            missing_optional.append(module)
    
    if missing_required:
        print(f"\n❌ Missing required dependencies: {', '.join(missing_required)}")
        print("Run: pip install -r requirements.txt")
        return False
    
    if missing_optional:
        print(f"\n⚠️  Optional dependencies not installed: {', '.join(missing_optional)}")
        print("Consider installing for full functionality:")
        print("pip install python-escpos reportlab")
        if platform.system() == "Windows":
            print("pip install pywin32")
        else:
            print("pip install pycups")
    
    return True

def check_installation():
    """Check if virtual printer system is properly installed"""
    print("\nChecking installation...")
    
    script_dir = Path(__file__).parent
    required_files = [
        'virtual_printer_main.py',
        'requirements.txt',
        'README.md'
    ]
    
    missing_files = []
    for file in required_files:
        if (script_dir / file).exists():
            print(f"✅ {file}")
        else:
            print(f"❌ {file}")
            missing_files.append(file)
    
    if missing_files:
        print(f"\n❌ Missing files: {', '.join(missing_files)}")
        return False
    
    return True

def setup_configuration():
    """Setup initial configuration"""
    print("\nSetting up configuration...")
    
    config_dir = Path.home() / ".virtual_printer"
    config_dir.mkdir(exist_ok=True)
    print(f"✅ Config directory: {config_dir}")
    
    # Check if configuration already exists
    config_file = config_dir / "config.json"
    if config_file.exists():
        print("✅ Configuration file exists")
        return True
    
    # Create initial configuration
    import json
    
    initial_config = {
        "api_base_url": "http://localhost:3000",
        "api_key": "",
        "default_printer": "",
        "pdf_save_path": str(Path.home() / "Downloads"),
        "printers": [],
        "auto_print": True,
        "poll_interval": 2,
        "max_retries": 3
    }
    
    try:
        with open(config_file, 'w') as f:
            json.dump(initial_config, f, indent=2)
        print("✅ Initial configuration created")
        return True
    except Exception as e:
        print(f"❌ Failed to create configuration: {e}")
        return False

def install_virtual_printer():
    """Install virtual printer driver"""
    print("\nVirtual Printer Driver Installation")
    print("=" * 40)
    
    system = platform.system().lower()
    
    if system == "windows":
        print("Windows detected:")
        print("1. The system will use 'Microsoft Print to PDF' as virtual printer")
        print("2. Print jobs will be intercepted automatically")
        print("3. No additional driver installation required for testing")
        print("\nFor production use, consider installing a custom driver:")
        print("   Run: python install.py")
        
    elif system == "linux":
        print("Linux detected:")
        print("Virtual printer requires CUPS integration.")
        print("Run the installer with administrator privileges:")
        print("   sudo python install.py")
        print("\nManual installation steps:")
        print("1. Copy backend script to /usr/lib/cups/backend/")
        print("2. Copy PPD file to /usr/share/cups/model/")
        print("3. Add printer with lpadmin command")
        
    elif system == "darwin":  # macOS
        print("macOS detected:")
        print("Virtual printer requires CUPS integration.")
        print("Run the installer with administrator privileges:")
        print("   sudo python install.py")
        print("\nManual installation steps:")
        print("1. Copy backend script to /usr/libexec/cups/backend/")
        print("2. Copy PPD file to /usr/share/cups/model/")
        print("3. Add printer with lpadmin command")
    
    else:
        print(f"Unsupported system: {system}")
        return False
    
    response = input("\nWould you like to run the automatic installer? (y/n): ").lower()
    if response == 'y':
        try:
            installer_script = Path(__file__).parent / "install.py"
            if installer_script.exists():
                if system != "windows":
                    print("Note: Administrator/root privileges required for installation")
                    if input("Continue? (y/n): ").lower() != 'y':
                        return False
                
                subprocess.run([sys.executable, str(installer_script)], check=True)
                print("✅ Installer completed")
                return True
            else:
                print("❌ Installer not found (install.py)")
                return False
        except subprocess.CalledProcessError as e:
            print(f"❌ Installation failed: {e}")
            return False
    
    return True

def test_system():
    """Run system tests"""
    print("\nRunning system tests...")
    
    test_script = Path(__file__).parent / "test_virtual_printer.py"
    if test_script.exists():
        try:
            subprocess.run([sys.executable, str(test_script), "unit"], check=True)
            print("✅ System tests passed")
            return True
        except subprocess.CalledProcessError:
            print("❌ System tests failed")
            return False
    else:
        print("⚠️  Test script not found, skipping tests")
        return True

def create_desktop_shortcut():
    """Create desktop shortcut"""
    print("\nCreating desktop shortcut...")
    
    try:
        desktop = Path.home() / "Desktop"
        if not desktop.exists():
            desktop = Path.home() / "Escritorio"  # Spanish
        if not desktop.exists():
            desktop = Path.home() / "Bureau"  # French
        if not desktop.exists():
            print("⚠️  Desktop directory not found, skipping shortcut creation")
            return True
        
        system = platform.system().lower()
        script_dir = Path(__file__).parent
        main_script = script_dir / "virtual_printer_main.py"
        
        if system == "windows":
            # Windows shortcut (.lnk file)
            try:
                import win32com.client
                
                shortcut_path = desktop / "Virtual Printer System.lnk"
                shell = win32com.client.Dispatch("WScript.Shell")
                shortcut = shell.CreateShortCut(str(shortcut_path))
                shortcut.Targetpath = sys.executable
                shortcut.Arguments = f'"{main_script}"'
                shortcut.WorkingDirectory = str(script_dir)
                shortcut.IconLocation = sys.executable
                shortcut.save()
                
                print(f"✅ Windows shortcut created: {shortcut_path}")
                return True
            except ImportError:
                print("⚠️  pywin32 not available, creating batch file instead")
                # Create batch file
                batch_path = desktop / "Virtual Printer System.bat"
                with open(batch_path, 'w') as f:
                    f.write(f'@echo off\n')
                    f.write(f'cd /d "{script_dir}"\n')
                    f.write(f'"{sys.executable}" "{main_script}"\n')
                    f.write('pause\n')
                print(f"✅ Batch file created: {batch_path}")
                return True
                
        else:
            # Unix-like systems (.desktop file)
            desktop_entry = f"""[Desktop Entry]
Version=1.0
Type=Application
Name=Virtual Printer System
Comment=Virtual Printer middleware for template-based printing
Exec={sys.executable} {main_script}
Icon=printer
Terminal=false
Categories=Office;Utility;
Path={script_dir}
"""
            
            shortcut_path = desktop / "Virtual Printer System.desktop"
            with open(shortcut_path, 'w') as f:
                f.write(desktop_entry)
            
            # Make executable
            os.chmod(shortcut_path, 0o755)
            
            print(f"✅ Desktop entry created: {shortcut_path}")
            return True
            
    except Exception as e:
        print(f"⚠️  Could not create desktop shortcut: {e}")
        return True  # Non-critical error

def show_quick_start_guide():
    """Show quick start guide"""
    print("\n" + "="*60)
    print("VIRTUAL PRINTER SYSTEM - QUICK START GUIDE")
    print("="*60)
    
    print("""
🚀 GETTING STARTED:

1. START THE APPLICATION:
   • Double-click the desktop shortcut, or
   • Run: python virtual_printer_main.py

2. CONFIGURE API SETTINGS:
   • Go to Configuration → API Settings
   • Set API Base URL: http://localhost:3000
   • Enter your API key
   • Test the connection

3. REFRESH TEMPLATES:
   • Go to "Create Print Job" tab
   • Click "Refresh Templates"
   • Configure field mappings for each template

4. ADD PRINTERS:
   • Go to Configuration → Printers
   • Add your physical/thermal printers
   • Test print functionality

5. START PRINTING:
   • Open Tally or any application
   • Print to "Virtual Printer System" (or configured printer name)
   • Map fields in the GUI interface
   • The system will automatically generate PDF and print

📋 IMPORTANT NOTES:

   • Ensure your PDF generation server is running on port 3000
   • For Tally integration, select the virtual printer from print dialog
   • Job status is shown in the "Job Queue" tab
   • All configuration is saved automatically

🔧 TROUBLESHOOTING:

   • If virtual printer is not visible, run the installer with admin rights
   • Check the job queue for error messages
   • Verify API connectivity in Configuration → API Settings
   • Review logs in ~/.virtual_printer/ directory

💡 TIPS:

   • Use "Load Sample Data" to test field mapping
   • Save field mappings for each template to avoid re-mapping
   • Configure multiple printers for different use cases
   • Use "Save PDF" printer type for archiving

📞 SUPPORT:

   • Check README.md for detailed documentation
   • Run test suite: python test_virtual_printer.py
   • Report issues on GitHub
   • Check the community forums for help
""")
    
    print("="*60)

def main():
    """Main startup function"""
    print("Virtual Printer System - Setup and Launcher")
    print("=" * 50)
    
    # Check system compatibility
    if not check_python_version():
        sys.exit(1)
    
    if not check_dependencies():
        response = input("\nInstall missing dependencies? (y/n): ").lower()
        if response == 'y':
            try:
                requirements_file = Path(__file__).parent / "requirements.txt"
                if requirements_file.exists():
                    subprocess.run([
                        sys.executable, "-m", "pip", "install", "-r", str(requirements_file)
                    ], check=True)
                    print("✅ Dependencies installed successfully")
                else:
                    print("❌ requirements.txt not found")
                    sys.exit(1)
            except subprocess.CalledProcessError as e:
                print(f"❌ Failed to install dependencies: {e}")
                sys.exit(1)
        else:
            print("❌ Cannot proceed without required dependencies")
            sys.exit(1)
    
    if not check_installation():
        print("❌ Installation incomplete")
        sys.exit(1)
    
    if not setup_configuration():
        print("❌ Configuration setup failed")
        sys.exit(1)
    
    # Show menu
    print("\n" + "="*50)
    print("VIRTUAL PRINTER SYSTEM - SETUP MENU")
    print("="*50)
    print("1. Run system tests")
    print("2. Install virtual printer driver")
    print("3. Create desktop shortcut")
    print("4. Start application")
    print("5. Show quick start guide")
    print("6. Exit")
    print("="*50)
    
    while True:
        choice = input("\nSelect option (1-6): ").strip()
        
        if choice == '1':
            test_system()
        elif choice == '2':
            install_virtual_printer()
        elif choice == '3':
            create_desktop_shortcut()
        elif choice == '4':
            # Start the main application
            main_script = Path(__file__).parent / "virtual_printer_main.py"
            if main_script.exists():
                print("\n🚀 Starting Virtual Printer System...")
                print("Close this window or press Ctrl+C to stop the application")
                try:
                    subprocess.run([sys.executable, str(main_script)], check=True)
                except KeyboardInterrupt:
                    print("\n✅ Application stopped by user")
                except subprocess.CalledProcessError as e:
                    print(f"❌ Application error: {e}")
            else:
                print("❌ Main application not found (virtual_printer_main.py)")
        elif choice == '5':
            show_quick_start_guide()
        elif choice == '6':
            print("👋 Goodbye!")
            break
        else:
            print("❌ Invalid choice. Please select 1-6.")
    
    print("\n✅ Setup completed successfully!")
    print("You can now use the Virtual Printer System.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Setup cancelled by user")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
    
    input("\nPress Enter to exit...")
