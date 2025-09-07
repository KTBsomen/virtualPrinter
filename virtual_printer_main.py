#!/usr/bin/env python3
"""
Virtual Printer System - Main Application
Cross-platform virtual printer middleware for Tally and other applications
"""

import sys
import os
import json
import time
import threading
import queue
import subprocess
import platform
import requests
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum

# GUI imports
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from tkinter.font import Font

# Printing imports
try:
    import win32print
    import win32api
    WIN32_AVAILABLE = True
except ImportError:
    WIN32_AVAILABLE = False

# Thermal printing
try:
    from escpos.printer import Network, Usb, Serial
    ESCPOS_AVAILABLE = True
except ImportError:
    ESCPOS_AVAILABLE = False

# PDF processing
try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter, A4
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


class JobStatus(Enum):
    PENDING = "Pending"
    PROCESSING = "Processing" 
    COMPLETED = "Completed"
    FAILED = "Failed"
    RETRY = "Retry"


class PrinterType(Enum):
    PHYSICAL = "Physical"
    THERMAL_ESCPOS = "Thermal ESC/POS"
    THERMAL_ZPL = "Thermal ZPL"
    THERMAL_TSPL = "Thermal TSPL"
    SAVE_PDF = "Save PDF"


@dataclass
class PrintJob:
    id: str
    template_id: str
    template_name: str
    print_data: Dict
    mapped_data: Dict
    status: JobStatus
    created_at: str
    printer_config: Dict
    s3_url: Optional[str] = None
    error_message: Optional[str] = None
    retry_count: int = 0


@dataclass
class PrinterConfig:
    name: str
    type: PrinterType
    connection: str  # IP, USB, Serial port, or file path
    enabled: bool = True
    additional_settings: Dict = None


class ConfigManager:
    """Manages application configuration"""
    
    def __init__(self):
        self.config_dir = Path.home() / ".virtual_printer"
        self.config_file = self.config_dir / "config.json"
        self.templates_file = self.config_dir / "templates.json"
        self.mappings_file = self.config_dir / "field_mappings.json"
        
        self.config_dir.mkdir(exist_ok=True)
        self.config = self.load_config()
    
    def load_config(self) -> Dict:
        """Load configuration from file"""
        default_config = {
            "api_base_url": "http://localhost:3000",
            "api_key": "test",
            "default_printer": "",
            "pdf_save_path": str(Path.home() / "Downloads"),
            "printers": [],
            "auto_print": True,
            "poll_interval": 2,
            "max_retries": 3
        }
        
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
                    # Merge with defaults for any missing keys
                    for key, value in default_config.items():
                        if key not in config:
                            config[key] = value
                    return config
            except Exception as e:
                print(f"Error loading config: {e}")
        
        return default_config
    
    def save_config(self):
        """Save configuration to file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def load_templates(self) -> List[Dict]:
        """Load cached templates"""
        if self.templates_file.exists():
            try:
                with open(self.templates_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading templates: {e}")
        return []
    
    def save_templates(self, templates: List[Dict]):
        """Save templates to cache"""
        try:
            with open(self.templates_file, 'w') as f:
                json.dump(templates, f, indent=2)
        except Exception as e:
            print(f"Error saving templates: {e}")
    
    def load_field_mappings(self) -> Dict:
        """Load field mappings for templates"""
        if self.mappings_file.exists():
            try:
                with open(self.mappings_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading mappings: {e}")
        return {}
    
    def save_field_mappings(self, mappings: Dict):
        """Save field mappings"""
        try:
            with open(self.mappings_file, 'w') as f:
                json.dump(mappings, f, indent=2)
        except Exception as e:
            print(f"Error saving mappings: {e}")


class APIClient:
    """Handles communication with the server API"""
    
    def __init__(self, config_manager: ConfigManager):
        self.config = config_manager
        self.session = requests.Session()
    
    def fetch_templates(self, limit: int = 50, cursor: str = None) -> Dict:
        """Fetch templates from server"""
        url = f"{self.config.config['api_base_url']}/get/my/templates"
        params = {"limit": limit}
        if cursor:
            params["cursor"] = cursor
        
        headers = {}
        if self.config.config['api_key']:
            headers['Authorization'] = f"Bearer {self.config.config['api_key']}"
        
        try:
            response = self.session.get(url, params=params, headers=headers, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            raise Exception(f"Failed to fetch templates: {e}")
    
    def get_template_details(self, template_id: str) -> Dict:
        """Get detailed template information"""
        # This would be implemented based on your actual API
        # For now, we'll use the template data from the cached templates
        templates = self.config.load_templates()
        for template in templates:
            if template.get('templateID') == template_id:
                return template
        raise Exception(f"Template {template_id} not found")
    
    def generate_pdf(self, template_id: str, data: Dict) -> str:
        """Generate PDF and return job ID"""
        url = f"{self.config.config['api_base_url']}/generate/pdf"
        
        payload = {
            "data": {
                "templateID": template_id,
                **data
            }
        }
        
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
        
        if self.config.config['api_key']:
            headers['Authorization'] = f"Bearer {self.config.config['api_key']}"
        
        try:
            response = self.session.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result = response.json()
            return result.get('job_id') or result.get('id') or str(int(time.time()))
        except Exception as e:
            raise Exception(f"Failed to generate PDF: {e}")
    
    def check_job_status(self, job_id: str) -> Dict:
        """Check PDF generation job status"""
        # This endpoint might not exist yet, so we'll simulate it
        # In a real implementation, this would poll the server
        url = f"{self.config.config['api_base_url']}/job-status/{job_id}"
        
        headers = {}
        if self.config.config['api_key']:
            headers['Authorization'] = f"Bearer {self.config.config['api_key']}"
        
        try:
            response = self.session.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                return response.json()
            else:
                # Simulate completion for testing
                return {
                    "status": "completed",
                    "pdf_url": f"https://example.com/pdfs/{job_id}.pdf"
                }
        except Exception:
            # Simulate completion for testing
            time.sleep(2)  # Simulate processing time
            return {
                "status": "completed", 
                "pdf_url": f"https://example.com/pdfs/{job_id}.pdf"
            }


class PrinterManager:
    """Manages different types of printers"""
    
    def __init__(self, config_manager: ConfigManager):
        self.config = config_manager
    
    def get_available_printers(self) -> List[str]:
        """Get list of available system printers"""
        printers = []
        
        if platform.system() == "Windows" and WIN32_AVAILABLE:
            try:
                printer_list = win32print.EnumPrinters(2)
                printers = [printer[2] for printer in printer_list]
            except Exception as e:
                print(f"Error getting Windows printers: {e}")
        else:
            # Unix-like systems
            try:
                result = subprocess.run(['lpstat', '-p'], capture_output=True, text=True)
                if result.returncode == 0:
                    for line in result.stdout.split('\n'):
                        if line.startswith('printer'):
                            printer_name = line.split()[1]
                            printers.append(printer_name)
            except Exception as e:
                print(f"Error getting Unix printers: {e}")
        
        return printers
    
    def print_pdf(self, pdf_path: str, printer_config: PrinterConfig) -> bool:
        """Print PDF to specified printer"""
        try:
            if printer_config.type == PrinterType.PHYSICAL.value:
                return self._print_to_physical_printer(pdf_path, printer_config)
            elif printer_config.type == PrinterType.THERMAL_ESCPOS.value:
                return self._print_to_thermal_escpos(pdf_path, printer_config)
            elif printer_config.type == PrinterType.SAVE_PDF.value:
                return self._save_pdf(pdf_path, printer_config)
            else:
                print(f"Printer type {printer_config.type} not implemented yet")
                return False
        except Exception as e:
            print(f"Error printing: {e}")
            return False
    
    def _print_to_physical_printer(self, pdf_path: str, printer_config: PrinterConfig) -> bool:
        """Print to physical printer"""
        if platform.system() == "Windows" and WIN32_AVAILABLE:
            try:
                win32api.ShellExecute(
                    0,
                    "print", 
                    pdf_path,
                    f'/d:"{printer_config.name}"',
                    ".",
                    0
                )
                return True
            except Exception as e:
                print(f"Windows print error: {e}")
                return False
        else:
            # Unix-like systems
            try:
                cmd = ['lpr', '-P', printer_config.name, pdf_path]
                result = subprocess.run(cmd, capture_output=True)
                return result.returncode == 0
            except Exception as e:
                print(f"Unix print error: {e}")
                return False
    
    def _print_to_thermal_escpos(self, pdf_path: str, printer_config: PrinterConfig) -> bool:
        """Print to thermal ESC/POS printer"""
        if not ESCPOS_AVAILABLE:
            print("ESC/POS library not available")
            return False
        
        try:
            # This is a simplified implementation
            # In practice, you'd need to convert PDF to ESC/POS commands
            if ":" in printer_config.connection:
                # Network printer
                host, port = printer_config.connection.split(":")
                printer = Network(host, int(port))
            else:
                # USB or Serial printer
                print("USB/Serial thermal printing not implemented in this demo")
                return False
            
            # Convert PDF to text/image and send to thermal printer
            # This is a placeholder - real implementation would need PDF parsing
            printer.text("Virtual Printer System\n")
            printer.text("PDF printed successfully\n")
            printer.text(f"File: {os.path.basename(pdf_path)}\n")
            printer.cut()
            return True
            
        except Exception as e:
            print(f"Thermal print error: {e}")
            return False

    def _save_pdf(self, pdf_path: str, printer_config: PrinterConfig) -> bool:
        """Save PDF to specified location"""
        try:
            save_dir = Path(printer_config.connection)
            save_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"print_{timestamp}.pdf"
            destination = save_dir / filename
            
            # Copy PDF to destination
            import shutil
            shutil.copy2(pdf_path, destination)
            print(f"PDF saved to: {destination}")
            return True
            
        except Exception as e:
            print(f"Save PDF error: {e}")
            return False


class VirtualPrinterService:
    """Main service that handles print jobs and PDF generation"""
    
    def __init__(self, config_manager: ConfigManager):
        self.config = config_manager
        self.api_client = APIClient(config_manager)
        self.printer_manager = PrinterManager(config_manager)
        
        self.job_queue = queue.Queue()
        self.jobs: Dict[str, PrintJob] = {}
        self.templates: List[Dict] = []
        self.field_mappings = {}
        
        self.running = False
        self.worker_thread = None
        
        self.load_data()
    
    def load_data(self):
        """Load templates and mappings"""
        self.templates = self.config.load_templates()
        self.field_mappings = self.config.load_field_mappings()
    
    def refresh_templates(self):
        """Fetch latest templates from server"""
        try:
            result = self.api_client.fetch_templates()
            self.templates = result.get('results', [])
            self.config.save_templates(self.templates)
            return True
        except Exception as e:
            print(f"Error refreshing templates: {e}")
            return False
    
    def start(self):
        """Start the background service"""
        if not self.running:
            self.running = True
            self.worker_thread = threading.Thread(target=self._worker, daemon=True)
            self.worker_thread.start()
    
    def stop(self):
        """Stop the background service"""
        self.running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=5)
    
    def _worker(self):
        """Background worker that processes print jobs"""
        while self.running:
            try:
                # Process pending jobs
                for job_id, job in list(self.jobs.items()):
                    if job.status == JobStatus.PENDING:
                        self._process_job(job)
                    elif job.status == JobStatus.PROCESSING:
                        self._check_job_status(job)
                
                time.sleep(self.config.config['poll_interval'])
            except Exception as e:
                print(f"Worker error: {e}")
                time.sleep(5)
    
    def _process_job(self, job: PrintJob):
        """Process a print job"""
        try:
            job.status = JobStatus.PROCESSING
            
            # Generate PDF via API
            job_id = self.api_client.generate_pdf(job.template_id, job.mapped_data)
            job.id = job_id
            
        except Exception as e:
            job.status = JobStatus.FAILED
            job.error_message = str(e)
            print(f"Job processing failed: {e}")
    
    def _check_job_status(self, job: PrintJob):
        """Check job status and download PDF if ready"""
        try:
            status_result = self.api_client.check_job_status(job.id)
            
            if status_result.get('status') == 'completed':
                pdf_url = status_result.get('pdf_url')
                if pdf_url:
                    # Download PDF
                    pdf_path = self._download_pdf(pdf_url, job.id)
                    if pdf_path:
                        # Print PDF
                        success = self._print_job_pdf(pdf_path, job)
                        if success:
                            job.status = JobStatus.COMPLETED
                        else:
                            job.status = JobStatus.FAILED
                            job.error_message = "Failed to print PDF"
                    else:
                        job.status = JobStatus.FAILED
                        job.error_message = "Failed to download PDF"
                else:
                    job.status = JobStatus.FAILED
                    job.error_message = "No PDF URL in response"
            elif status_result.get('status') == 'failed':
                job.status = JobStatus.FAILED
                job.error_message = "PDF generation failed"
                
        except Exception as e:
            job.retry_count += 1
            if job.retry_count >= self.config.config['max_retries']:
                job.status = JobStatus.FAILED
                job.error_message = f"Max retries exceeded: {e}"
            else:
                job.status = JobStatus.RETRY
                print(f"Job retry {job.retry_count}: {e}")
    
    def _download_pdf(self, url: str, job_id: str) -> Optional[str]:
        """Download PDF from S3 URL"""
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            # Save to temp file
            temp_dir = Path(tempfile.gettempdir()) / "virtual_printer"
            temp_dir.mkdir(exist_ok=True)
            
            pdf_path = temp_dir / f"{job_id}.pdf"
            with open(pdf_path, 'wb') as f:
                f.write(response.content)
            
            return str(pdf_path)
            
        except Exception as e:
            print(f"PDF download error: {e}")
            return None
    
    def _print_job_pdf(self, pdf_path: str, job: PrintJob) -> bool:
        """Print the downloaded PDF"""
        printer_config = PrinterConfig(**job.printer_config)
        return self.printer_manager.print_pdf(pdf_path, printer_config)
    
    def create_print_job(self, template_id: str, print_data: Dict, mapped_data: Dict, printer_config: Dict) -> str:
        """Create a new print job"""
        job_id = f"job_{int(time.time() * 1000)}"
        
        template = next((t for t in self.templates if t['templateID'] == template_id), None)
        template_name = template['name'] if template else "Unknown"
        
        job = PrintJob(
            id=job_id,
            template_id=template_id,
            template_name=template_name,
            print_data=print_data,
            mapped_data=mapped_data,
            status=JobStatus.PENDING,
            created_at=datetime.now().isoformat(),
            printer_config=printer_config
        )
        
        self.jobs[job_id] = job
        return job_id
    
    def get_job_status(self, job_id: str) -> Optional[PrintJob]:
        """Get job status"""
        return self.jobs.get(job_id)
    
    def get_all_jobs(self) -> List[PrintJob]:
        """Get all jobs sorted by creation time"""
        return sorted(self.jobs.values(), key=lambda j: j.created_at, reverse=True)
    
    def save_field_mapping(self, template_id: str, mapping: Dict):
        """Save field mapping for a template"""
        self.field_mappings[template_id] = mapping
        self.config.save_field_mappings(self.field_mappings)
    
    def get_field_mapping(self, template_id: str) -> Dict:
        """Get field mapping for a template"""
        return self.field_mappings.get(template_id, {})


class VirtualPrinterGUI:
    """Main GUI application"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Virtual Printer System")
        self.root.geometry("1200x800")
        
        # Initialize services
        self.config_manager = ConfigManager()
        self.service = VirtualPrinterService(self.config_manager)
        
        # GUI variables
        self.selected_template = tk.StringVar()
        self.selected_printer = tk.StringVar()
        
        # Create GUI
        self.create_widgets()
        self.setup_menu()
        
        # Start service
        self.service.start()
        
        # Refresh data
        self.refresh_templates()
        self.refresh_jobs()
        
        # Start periodic updates
        self.root.after(2000, self.update_job_status)
    
    def create_widgets(self):
        """Create main GUI widgets"""
        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Job Queue Tab
        self.create_job_queue_tab()
        
        # Print Job Tab
        self.create_print_job_tab()
        
        # Configuration Tab
        self.create_config_tab()
    
    def create_job_queue_tab(self):
        """Create job queue tab"""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="Job Queue")
        
        # Toolbar
        toolbar = ttk.Frame(frame)
        toolbar.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(toolbar, text="Refresh", command=self.refresh_jobs).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(toolbar, text="Clear Completed", command=self.clear_completed_jobs).pack(side=tk.LEFT)
        
        # Job list
        columns = ("ID", "Template", "Status", "Created", "Progress")
        self.job_tree = ttk.Treeview(frame, columns=columns, show="headings", height=20)
        
        # Configure columns
        self.job_tree.heading("ID", text="Job ID")
        self.job_tree.heading("Template", text="Template")
        self.job_tree.heading("Status", text="Status") 
        self.job_tree.heading("Created", text="Created")
        self.job_tree.heading("Progress", text="Progress")
        
        self.job_tree.column("ID", width=100)
        self.job_tree.column("Template", width=200)
        self.job_tree.column("Status", width=100)
        self.job_tree.column("Created", width=150)
        self.job_tree.column("Progress", width=200)
        
        # Scrollbar for job list
        job_scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.job_tree.yview)
        self.job_tree.configure(yscrollcommand=job_scrollbar.set)
        
        # Pack job list and scrollbar
        self.job_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0), pady=5)
        job_scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 5), pady=5)
    
    def create_print_job_tab(self):
        """Create print job creation tab"""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="Create Print Job")
        
        # Main container with scrollbar
        canvas = tk.Canvas(frame)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Template Selection
        template_frame = ttk.LabelFrame(scrollable_frame, text="Template Selection", padding=10)
        template_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(template_frame, text="Template:").pack(anchor=tk.W)
        self.template_combo = ttk.Combobox(template_frame, textvariable=self.selected_template, state="readonly")
        self.template_combo.pack(fill=tk.X, pady=(5, 10))
        self.template_combo.bind("<<ComboboxSelected>>", self.on_template_selected)
        
        ttk.Button(template_frame, text="Refresh Templates", command=self.refresh_templates).pack(anchor=tk.W)
        
        # Field Mapping Section
        self.mapping_frame = ttk.LabelFrame(scrollable_frame, text="Field Mapping", padding=10)
        self.mapping_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Print Data Input (simulating input from Tally)
        input_frame = ttk.LabelFrame(scrollable_frame, text="Print Data (from Application)", padding=10)
        input_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.input_text = scrolledtext.ScrolledText(input_frame, height=8)
        self.input_text.pack(fill=tk.X, pady=5)
        
        # Sample data button
        ttk.Button(input_frame, text="Load Sample Data", command=self.load_sample_data).pack(anchor=tk.W)
        
        # Printer Selection
        printer_frame = ttk.LabelFrame(scrollable_frame, text="Printer Selection", padding=10)
        printer_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(printer_frame, text="Printer:").pack(anchor=tk.W)
        self.printer_combo = ttk.Combobox(printer_frame, textvariable=self.selected_printer, state="readonly")
        self.printer_combo.pack(fill=tk.X, pady=(5, 10))
        
        # Print button
        ttk.Button(printer_frame, text="Create Print Job", command=self.create_print_job, 
                  style="Accent.TButton").pack(fill=tk.X, pady=10)
        
        # Pack canvas and scrollbar
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Store references for field mapping
        self.field_mapping_widgets = {}
    
    def create_config_tab(self):
        """Create configuration tab"""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="Configuration")
        
        # Create notebook for config sections
        config_notebook = ttk.Notebook(frame)
        config_notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # General settings
        self.create_general_config(config_notebook)
        
        # Printer settings  
        self.create_printer_config(config_notebook)
        
        # API settings
        self.create_api_config(config_notebook)
    
    def create_general_config(self, parent):
        """Create general configuration tab"""
        frame = ttk.Frame(parent)
        parent.add(frame, text="General")
        
        # PDF save path
        pdf_frame = ttk.LabelFrame(frame, text="PDF Settings", padding=10)
        pdf_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(pdf_frame, text="Default PDF Save Path:").pack(anchor=tk.W)
        
        path_frame = ttk.Frame(pdf_frame)
        path_frame.pack(fill=tk.X, pady=5)
        
        self.pdf_path_var = tk.StringVar(value=self.config_manager.config['pdf_save_path'])
        pdf_entry = ttk.Entry(path_frame, textvariable=self.pdf_path_var)
        pdf_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        ttk.Button(path_frame, text="Browse", 
                  command=lambda: self.browse_folder(self.pdf_path_var)).pack(side=tk.RIGHT, padx=(5, 0))
        
        # Other settings
        other_frame = ttk.LabelFrame(frame, text="Other Settings", padding=10)
        other_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.auto_print_var = tk.BooleanVar(value=self.config_manager.config['auto_print'])
        ttk.Checkbutton(other_frame, text="Auto-print when PDF is ready", 
                       variable=self.auto_print_var).pack(anchor=tk.W)
        
        ttk.Label(other_frame, text="Poll Interval (seconds):").pack(anchor=tk.W, pady=(10, 0))
        self.poll_interval_var = tk.IntVar(value=self.config_manager.config['poll_interval'])
        ttk.Spinbox(other_frame, from_=1, to=60, textvariable=self.poll_interval_var).pack(anchor=tk.W)
        
        ttk.Label(other_frame, text="Max Retries:").pack(anchor=tk.W, pady=(10, 0))
        self.max_retries_var = tk.IntVar(value=self.config_manager.config['max_retries'])
        ttk.Spinbox(other_frame, from_=1, to=10, textvariable=self.max_retries_var).pack(anchor=tk.W)
        
        # Save button
        ttk.Button(frame, text="Save Settings", command=self.save_general_config).pack(pady=10)
    
    def create_printer_config(self, parent):
        """Create printer configuration tab"""
        frame = ttk.Frame(parent)
        parent.add(frame, text="Printers")
        
        # Available printers
        printers_frame = ttk.LabelFrame(frame, text="Available Printers", padding=10)
        printers_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Printer list
        printer_columns = ("Name", "Type", "Connection", "Status")
        self.printer_tree = ttk.Treeview(printers_frame, columns=printer_columns, show="headings", height=10)
        
        for col in printer_columns:
            self.printer_tree.heading(col, text=col)
            self.printer_tree.column(col, width=150)
        
        self.printer_tree.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Printer buttons
        printer_btn_frame = ttk.Frame(printers_frame)
        printer_btn_frame.pack(fill=tk.X)
        
        ttk.Button(printer_btn_frame, text="Add Printer", command=self.add_printer_dialog).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(printer_btn_frame, text="Edit Printer", command=self.edit_printer_dialog).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(printer_btn_frame, text="Remove Printer", command=self.remove_printer).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(printer_btn_frame, text="Test Print", command=self.test_print).pack(side=tk.LEFT)
        
        # Refresh printer list
        self.refresh_printer_list()
    
    def create_api_config(self, parent):
        """Create API configuration tab"""
        frame = ttk.Frame(parent)
        parent.add(frame, text="API Settings")
        
        api_frame = ttk.LabelFrame(frame, text="Server Configuration", padding=10)
        api_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(api_frame, text="API Base URL:").pack(anchor=tk.W)
        self.api_url_var = tk.StringVar(value=self.config_manager.config['api_base_url'])
        ttk.Entry(api_frame, textvariable=self.api_url_var).pack(fill=tk.X, pady=(5, 10))
        
        ttk.Label(api_frame, text="API Key:").pack(anchor=tk.W)
        self.api_key_var = tk.StringVar(value=self.config_manager.config['api_key'])
        ttk.Entry(api_frame, textvariable=self.api_key_var, show="*").pack(fill=tk.X, pady=(5, 10))
        
        # Test connection button
        ttk.Button(api_frame, text="Test Connection", command=self.test_api_connection).pack(anchor=tk.W)
        
        # Save button
        ttk.Button(frame, text="Save API Settings", command=self.save_api_config).pack(pady=10)
    
    def setup_menu(self):
        """Setup application menu"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Import Sample Data", command=self.load_sample_data)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        
        # Tools menu
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Tools", menu=tools_menu)
        tools_menu.add_command(label="Refresh Templates", command=self.refresh_templates)
        tools_menu.add_command(label="Clear Job History", command=self.clear_all_jobs)
        tools_menu.add_command(label="Install Virtual Printer", command=self.install_virtual_printer)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self.show_about)
    
    def refresh_templates(self):
        """Refresh templates from server"""
        try:
            if self.service.refresh_templates():
                # Update combo box
                template_names = [f"{t['name']} ({t['templateID']})" for t in self.service.templates]
                self.template_combo['values'] = template_names
                messagebox.showinfo("Success", "Templates refreshed successfully!")
            else:
                messagebox.showerror("Error", "Failed to refresh templates. Using cached templates.")
                # Load from cache
                template_names = [f"{t['name']} ({t['templateID']})" for t in self.service.templates]
                self.template_combo['values'] = template_names
        except Exception as e:
            messagebox.showerror("Error", f"Failed to refresh templates: {e}")
    
    def on_template_selected(self, event=None):
        """Handle template selection"""
        selection = self.selected_template.get()
        if not selection:
            return
        
        # Extract template ID from selection
        template_id = selection.split("(")[-1].rstrip(")")
        
        # Find template details
        template = next((t for t in self.service.templates if t['templateID'] == template_id), None)
        if not template:
            return
        
        # Clear existing mapping widgets
        for widget in self.field_mapping_widgets.values():
            print(widget)
            widget.set("")
        self.field_mapping_widgets.clear()
        
        # Create field mapping interface
        self.create_field_mapping_interface(template)
    
    def create_field_mapping_interface(self, template):
        """Create field mapping interface for selected template"""
        variables = template.get('variables', {})
        
        # Get existing mapping
        existing_mapping = self.service.get_field_mapping(template['templateID'])
        
        row = 0
        
        # Text variables
        if 'variables' in variables:
            ttk.Label(self.mapping_frame, text="Text Fields:", font=('TkDefaultFont', 10, 'bold')).grid(
                row=row, column=0, columnspan=3, sticky=tk.W, pady=(10, 5))
            row += 1
            
            for field_name in variables['variables']:
                # Field label
                ttk.Label(self.mapping_frame, text=f"{field_name}:").grid(
                    row=row, column=0, sticky=tk.W, padx=(0, 10), pady=2)
                
                # Mapping entry
                var = tk.StringVar(value=existing_mapping.get(field_name, ''))
                entry = ttk.Entry(self.mapping_frame, textvariable=var, width=30)
                entry.grid(row=row, column=1, sticky=tk.W, padx=(0, 10), pady=2)
                
                # Store widget reference
                self.field_mapping_widgets[field_name] = var
                
                # Help text
                ttk.Label(self.mapping_frame, text="(JSON path, e.g., customer.name)", 
                         foreground="gray").grid(row=row, column=2, sticky=tk.W, pady=2)
                
                row += 1
        
        # List variables (tables)
        if 'lists' in variables:
            ttk.Label(self.mapping_frame, text="Table Fields:", font=('TkDefaultFont', 10, 'bold')).grid(
                row=row, column=0, columnspan=3, sticky=tk.W, pady=(20, 5))
            row += 1
            
            for list_name, fields in variables['lists'].items():
                ttk.Label(self.mapping_frame, text=f"{list_name} table:", 
                         font=('TkDefaultFont', 9, 'bold')).grid(
                    row=row, column=0, columnspan=3, sticky=tk.W, pady=(10, 5))
                row += 1
                
                for field in fields:
                    # Field label
                    ttk.Label(self.mapping_frame, text=f"  {field}:").grid(
                        row=row, column=0, sticky=tk.W, padx=(20, 10), pady=2)
                    
                    # Mapping entry
                    field_key = f"{list_name}.{field}"
                    var = tk.StringVar(value=existing_mapping.get(field_key, ''))
                    entry = ttk.Entry(self.mapping_frame, textvariable=var, width=30)
                    entry.grid(row=row, column=1, sticky=tk.W, padx=(0, 10), pady=2)
                    
                    # Store widget reference
                    self.field_mapping_widgets[field_key] = var
                    
                    # Help text
                    ttk.Label(self.mapping_frame, text="(JSON path for array items)", 
                             foreground="gray").grid(row=row, column=2, sticky=tk.W, pady=2)
                    
                    row += 1
        
        # Save mapping button
        ttk.Button(self.mapping_frame, text="Save Field Mapping", 
                  command=self.save_field_mapping).grid(row=row, column=0, columnspan=3, pady=20)
    
    def save_field_mapping(self):
        """Save current field mapping"""
        selection = self.selected_template.get()
        if not selection:
            return
        
        template_id = selection.split("(")[-1].rstrip(")")
        
        # Collect mapping data
        mapping = {}
        for field_name, var in self.field_mapping_widgets.items():
            value = var.get().strip()
            if value:
                mapping[field_name] = value
        
        # Save mapping
        self.service.save_field_mapping(template_id, mapping)
        messagebox.showinfo("Success", "Field mapping saved successfully!")
    
    def load_sample_data(self):
        """Load sample print data"""
        sample_data = {
            "company_address": "123 Business Street, City, State 12345",
            "company_email": "contact@business.com",
            "client_name": "John Doe",
            "client_address": "456 Customer Ave, Town, State 67890",
            "invoice_number": "INV-001",
            "invoice_date": datetime.now().strftime("%Y-%m-%d"),
            "subtotal": "1000.00",
            "gst_total": "180.00",
            "total_amount": "1180.00",
            "footer_text": "Thank you for your business!",
            "list": [
                {
                    "item_name": "Product A",
                    "quantity": "2",
                    "price": "250.00",
                    "gst": "45.00",
                    "total": "545.00"
                },
                {
                    "item_name": "Product B",
                    "quantity": "1",
                    "price": "750.00",
                    "gst": "135.00",
                    "total": "885.00"
                }
            ]
        }
        
        self.input_text.delete(1.0, tk.END)
        self.input_text.insert(1.0, json.dumps(sample_data, indent=2))
    
    def create_print_job(self):
        """Create a new print job"""
        # Validate inputs
        if not self.selected_template.get():
            messagebox.showerror("Error", "Please select a template")
            return
        
        if not self.selected_printer.get():
            messagebox.showerror("Error", "Please select a printer")
            return
        
        # Get template ID
        template_id = self.selected_template.get().split("(")[-1].rstrip(")")
        
        # Parse input data
        try:
            print_data = json.loads(self.input_text.get(1.0, tk.END))
        except json.JSONDecodeError as e:
            messagebox.showerror("Error", f"Invalid JSON in print data: {e}")
            return
        
        # Apply field mapping
        mapping = self.service.get_field_mapping(template_id)
        mapped_data = self.apply_field_mapping(print_data, mapping)
        
        # Get printer configuration
        printer_name = self.selected_printer.get()
        printer_config = self.get_printer_config(printer_name)
        
        if not printer_config:
            messagebox.showerror("Error", "Printer configuration not found")
            return
        
        # Create job
        try:
            job_id = self.service.create_print_job(template_id, print_data, mapped_data, printer_config)
            messagebox.showinfo("Success", f"Print job created: {job_id}")
            
            # Switch to job queue tab
            self.notebook.select(0)
            self.refresh_jobs()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to create print job: {e}")
    
    def apply_field_mapping(self, data: Dict, mapping: Dict) -> Dict:
        """Apply field mapping to input data"""
        mapped = {}
        
        def get_nested_value(obj, path):
            """Get value from nested object using dot notation"""
            try:
                keys = path.split('.')
                value = obj
                for key in keys:
                    if isinstance(value, list) and key.isdigit():
                        value = value[int(key)]
                    else:
                        value = value[key]
                return value
            except (KeyError, IndexError, TypeError):
                return ""
        
        for template_field, data_path in mapping.items():
            if not data_path:
                continue
            
            if '.' in template_field and not template_field.startswith('list.'):
                # Handle table fields
                table_name, field_name = template_field.split('.', 1)
                
                if table_name not in mapped:
                    mapped[table_name] = []
                
                # Handle array mapping
                if data_path.startswith('[') or 'list' in data_path.lower():
                    source_list = get_nested_value(data, data_path.replace('[*]', ''))
                    if isinstance(source_list, list):
                        for i, item in enumerate(source_list):
                            if len(mapped[table_name]) <= i:
                                mapped[table_name].append({})
                            mapped[table_name][i][field_name] = get_nested_value(item, field_name)
            else:
                # Handle simple fields
                mapped[template_field] = get_nested_value(data, data_path)
        
        return mapped
    
    def get_printer_config(self, printer_name: str) -> Optional[Dict]:
        """Get printer configuration by name"""
        for printer in self.config_manager.config.get('printers', []):
            if printer['name'] == printer_name:
                return printer
        return None
    
    def refresh_jobs(self):
        """Refresh job list display"""
        # Clear existing items
        for item in self.job_tree.get_children():
            self.job_tree.delete(item)
        
        # Add jobs
        jobs = self.service.get_all_jobs()
        for job in jobs:
            created_time = datetime.fromisoformat(job.created_at).strftime("%Y-%m-%d %H:%M")
            
            progress = ""
            if job.status == JobStatus.PROCESSING:
                progress = "Generating PDF..."
            elif job.status == JobStatus.COMPLETED:
                progress = "Completed"
            elif job.status == JobStatus.FAILED:
                progress = job.error_message or "Failed"
            elif job.status == JobStatus.RETRY:
                progress = f"Retry {job.retry_count}"
            
            self.job_tree.insert("", tk.END, values=(
                job.id[:8] + "...",
                job.template_name,
                job.status.value,
                created_time,
                progress
            ))
        
        # Update printer combo
        printers = self.get_configured_printers()
        self.printer_combo['values'] = printers
    
    def get_configured_printers(self) -> List[str]:
        """Get list of configured printers"""
        printers = []
        for printer in self.config_manager.config.get('printers', []):
            if printer.get('enabled', True):
                printers.append(printer['name'])
        return printers
    
    def clear_completed_jobs(self):
        """Clear completed jobs from the list"""
        completed_jobs = [job_id for job_id, job in self.service.jobs.items() 
                         if job.status == JobStatus.COMPLETED]
        
        for job_id in completed_jobs:
            del self.service.jobs[job_id]
        
        self.refresh_jobs()
        messagebox.showinfo("Success", f"Cleared {len(completed_jobs)} completed jobs")
    
    def clear_all_jobs(self):
        """Clear all jobs"""
        if messagebox.askyesno("Confirm", "Are you sure you want to clear all job history?"):
            self.service.jobs.clear()
            self.refresh_jobs()
            messagebox.showinfo("Success", "All jobs cleared")
    
    def update_job_status(self):
        """Periodic update of job status display"""
        self.refresh_jobs()
        self.root.after(5000, self.update_job_status)  # Update every 5 seconds
    
    def browse_folder(self, var):
        """Browse for folder selection"""
        folder = filedialog.askdirectory()
        if folder:
            var.set(folder)
    
    def save_general_config(self):
        """Save general configuration"""
        self.config_manager.config['pdf_save_path'] = self.pdf_path_var.get()
        self.config_manager.config['auto_print'] = self.auto_print_var.get()
        self.config_manager.config['poll_interval'] = self.poll_interval_var.get()
        self.config_manager.config['max_retries'] = self.max_retries_var.get()
        
        self.config_manager.save_config()
        messagebox.showinfo("Success", "Settings saved successfully!")
    
    def save_api_config(self):
        """Save API configuration"""
        self.config_manager.config['api_base_url'] = self.api_url_var.get()
        self.config_manager.config['api_key'] = self.api_key_var.get()
        
        self.config_manager.save_config()
        messagebox.showinfo("Success", "API settings saved successfully!")
    
    def test_api_connection(self):
        """Test API connection"""
        try:
            # Update config temporarily
            old_url = self.service.api_client.config.config['api_base_url']
            old_key = self.service.api_client.config.config['api_key']
            
            self.service.api_client.config.config['api_base_url'] = self.api_url_var.get()
            self.service.api_client.config.config['api_key'] = self.api_key_var.get()
            
            # Test connection
            result = self.service.api_client.fetch_templates(limit=1)
            messagebox.showinfo("Success", "API connection successful!")
            
            # Restore original config
            self.service.api_client.config.config['api_base_url'] = old_url
            self.service.api_client.config.config['api_key'] = old_key
            
        except Exception as e:
            messagebox.showerror("Error", f"API connection failed: {e}")
    
    def add_printer_dialog(self):
        """Show add printer dialog"""
        PrinterConfigDialog(self.root, self.config_manager, callback=self.refresh_printer_list)
    
    def edit_printer_dialog(self):
        """Show edit printer dialog"""
        selection = self.printer_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a printer to edit")
            return
        
        item = self.printer_tree.item(selection[0])
        printer_name = item['values'][0]
        
        # Find printer config
        printer_config = None
        for printer in self.config_manager.config.get('printers', []):
            if printer['name'] == printer_name:
                printer_config = printer
                break
        
        if printer_config:
            PrinterConfigDialog(self.root, self.config_manager, 
                              printer_config=printer_config, callback=self.refresh_printer_list)
    
    def remove_printer(self):
        """Remove selected printer"""
        selection = self.printer_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a printer to remove")
            return
        
        item = self.printer_tree.item(selection[0])
        printer_name = item['values'][0]
        
        if messagebox.askyesno("Confirm", f"Remove printer '{printer_name}'?"):
            printers = self.config_manager.config.get('printers', [])
            self.config_manager.config['printers'] = [p for p in printers if p['name'] != printer_name]
            self.config_manager.save_config()
            self.refresh_printer_list()
    
    def test_print(self):
        """Test print to selected printer"""
        selection = self.printer_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a printer to test")
            return
        
        item = self.printer_tree.item(selection[0])
        printer_name = item['values'][0]
        
        # Create a test PDF
        test_pdf = self.create_test_pdf()
        if test_pdf:
            printer_config = self.get_printer_config(printer_name)
            if printer_config:
                config_obj = PrinterConfig(**printer_config)
                success = self.service.printer_manager.print_pdf(test_pdf, config_obj)
                
                if success:
                    messagebox.showinfo("Success", "Test print sent successfully!")
                else:
                    messagebox.showerror("Error", "Test print failed!")
            else:
                messagebox.showerror("Error", "Printer configuration not found!")
        else:
            messagebox.showerror("Error", "Failed to create test PDF!")
    
    def create_test_pdf(self) -> Optional[str]:
        """Create a test PDF for printing"""
        try:
            temp_dir = Path(tempfile.gettempdir()) / "virtual_printer"
            temp_dir.mkdir(exist_ok=True)
            
            test_file = temp_dir / "test_print.pdf"
            
            if REPORTLAB_AVAILABLE:
                from reportlab.pdfgen import canvas
                from reportlab.lib.pagesizes import letter
                
                c = canvas.Canvas(str(test_file), pagesize=letter)
                c.drawString(100, 750, "Virtual Printer System - Test Print")
                c.drawString(100, 700, f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                c.drawString(100, 650, "This is a test print to verify printer configuration.")
                c.drawString(100, 600, "If you can see this, your printer is working correctly!")
                c.save()
                
                return str(test_file)
            else:
                # Create simple text file if reportlab not available
                with open(test_file.with_suffix('.txt'), 'w') as f:
                    f.write("Virtual Printer System - Test Print\n")
                    f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("This is a test print to verify printer configuration.\n")
                
                return str(test_file.with_suffix('.txt'))
                
        except Exception as e:
            print(f"Error creating test PDF: {e}")
            return None
    
    def refresh_printer_list(self):
        """Refresh printer list display"""
        # Clear existing items
        for item in self.printer_tree.get_children():
            self.printer_tree.delete(item)
        
        # Add configured printers
        for printer in self.config_manager.config.get('printers', []):
            status = "Enabled" if printer.get('enabled', True) else "Disabled"
            self.printer_tree.insert("", tk.END, values=(
                printer['name'],
                printer['type'],
                printer['connection'],
                status
            ))
    
    def install_virtual_printer(self):
        """Show virtual printer installation instructions"""
        VirtualPrinterInstaller.show_installation_dialog(self.root)
    
    def show_about(self):
        """Show about dialog"""
        about_text = """Virtual Printer System v1.0

A cross-platform virtual printer middleware that acts as a bridge between applications like Tally and physical/thermal printers.

Features:
• Cross-platform virtual printer driver
• Template-based PDF generation
• Support for physical and thermal printers
• Field mapping and offline processing
• Job queue management
• Multiple printer type support

Developed for seamless printing integration."""
        
        messagebox.showinfo("About Virtual Printer System", about_text)
    
    def run(self):
        """Run the GUI application"""
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()
    
    def on_closing(self):
        """Handle application closing"""
        self.service.stop()
        self.root.destroy()


class PrinterConfigDialog:
    """Dialog for configuring printers"""
    
    def __init__(self, parent, config_manager, printer_config=None, callback=None):
        self.config_manager = config_manager
        self.printer_config = printer_config
        self.callback = callback
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Printer Configuration")
        self.dialog.geometry("500x400")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        self.create_widgets()
        
        # Center dialog
        self.dialog.update_idletasks()
        x = (parent.winfo_screenwidth() // 2) - (self.dialog.winfo_width() // 2)
        y = (parent.winfo_screenheight() // 2) - (self.dialog.winfo_height() // 2)
        self.dialog.geometry(f"+{x}+{y}")
    
    def create_widgets(self):
        """Create dialog widgets"""
        # Main frame
        main_frame = ttk.Frame(self.dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Printer name
        ttk.Label(main_frame, text="Printer Name:").pack(anchor=tk.W)
        self.name_var = tk.StringVar(value=self.printer_config['name'] if self.printer_config else '')
        ttk.Entry(main_frame, textvariable=self.name_var).pack(fill=tk.X, pady=(5, 15))
        
        # Printer type
        ttk.Label(main_frame, text="Printer Type:").pack(anchor=tk.W)
        self.type_var = tk.StringVar(value=self.printer_config['type'] if self.printer_config else PrinterType.PHYSICAL.value)
        type_combo = ttk.Combobox(main_frame, textvariable=self.type_var, values=[t.value for t in PrinterType], state="readonly")
        type_combo.pack(fill=tk.X, pady=(5, 15))
        type_combo.bind("<<ComboboxSelected>>", self.on_type_changed)
        
        # Connection frame
        self.connection_frame = ttk.Frame(main_frame)
        self.connection_frame.pack(fill=tk.X, pady=(0, 15))
        
        # Connection details (will be populated based on type)
        self.connection_var = tk.StringVar(value=self.printer_config['connection'] if self.printer_config else '')
        
        # Create initial connection interface
        self.create_connection_interface()
        
        # Enabled checkbox
        self.enabled_var = tk.BooleanVar(value=self.printer_config.get('enabled', True) if self.printer_config else True)
        ttk.Checkbutton(main_frame, text="Enabled", variable=self.enabled_var).pack(anchor=tk.W, pady=(0, 20))
        
        # Buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X)
        
        ttk.Button(button_frame, text="Save", command=self.save_printer).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(button_frame, text="Cancel", command=self.dialog.destroy).pack(side=tk.RIGHT)
        
        if self.type_var.get() == PrinterType.PHYSICAL.value:
            ttk.Button(button_frame, text="Detect Printers", command=self.detect_printers).pack(side=tk.LEFT)
    
    def on_type_changed(self, event=None):
        """Handle printer type change"""
        # Clear connection frame
        for widget in self.connection_frame.winfo_children():
            widget.destroy()
        
        self.create_connection_interface()
    
    def create_connection_interface(self):
        """Create connection interface based on printer type"""
        printer_type = self.type_var.get()
        
        if printer_type == PrinterType.PHYSICAL.value:
            ttk.Label(self.connection_frame, text="Printer Name:").pack(anchor=tk.W)
            
            # Dropdown for system printers
            printer_manager = PrinterManager(self.config_manager)
            available_printers = printer_manager.get_available_printers()
            
            self.printer_combo = ttk.Combobox(self.connection_frame, textvariable=self.connection_var, values=available_printers)
            self.printer_combo.pack(fill=tk.X, pady=5)
            
        elif printer_type in [PrinterType.THERMAL_ESCPOS.value, PrinterType.THERMAL_ZPL.value, PrinterType.THERMAL_TSPL.value]:
            ttk.Label(self.connection_frame, text="Connection (IP:Port or USB/Serial):").pack(anchor=tk.W)
            ttk.Entry(self.connection_frame, textvariable=self.connection_var).pack(fill=tk.X, pady=5)
            
            ttk.Label(self.connection_frame, text="Examples:", foreground="gray").pack(anchor=tk.W)
            ttk.Label(self.connection_frame, text="• Network: 192.168.1.100:9100", foreground="gray").pack(anchor=tk.W)
            ttk.Label(self.connection_frame, text="• USB: /dev/usb/lp0 (Linux) or USB001 (Windows)", foreground="gray").pack(anchor=tk.W)
            ttk.Label(self.connection_frame, text="• Serial: COM1 (Windows) or /dev/ttyUSB0 (Linux)", foreground="gray").pack(anchor=tk.W)
            
        elif printer_type == PrinterType.SAVE_PDF.value:
            ttk.Label(self.connection_frame, text="Save Directory:").pack(anchor=tk.W)
            
            dir_frame = ttk.Frame(self.connection_frame)
            dir_frame.pack(fill=tk.X, pady=5)
            
            ttk.Entry(dir_frame, textvariable=self.connection_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
            ttk.Button(dir_frame, text="Browse", command=self.browse_directory).pack(side=tk.RIGHT, padx=(5, 0))
    
    def browse_directory(self):
        """Browse for directory selection"""
        directory = filedialog.askdirectory()
        if directory:
            self.connection_var.set(directory)
    
    def detect_printers(self):
        """Detect and refresh available printers"""
        printer_manager = PrinterManager(self.config_manager)
        printers = printer_manager.get_available_printers()
        
        if hasattr(self, 'printer_combo'):
            self.printer_combo['values'] = printers
            messagebox.showinfo("Success", f"Found {len(printers)} printers")
    
    def save_printer(self):
        """Save printer configuration"""
        if not self.name_var.get().strip():
            messagebox.showerror("Error", "Please enter a printer name")
            return
        
        if not self.connection_var.get().strip():
            messagebox.showerror("Error", "Please specify connection details")
            return
        
        printer_config = {
            'name': self.name_var.get().strip(),
            'type': self.type_var.get(),
            'connection': self.connection_var.get().strip(),
            'enabled': self.enabled_var.get(),
            'additional_settings': {}
        }
        
        # Get existing printers
        printers = self.config_manager.config.get('printers', [])
        
        if self.printer_config:
            # Update existing printer
            for i, printer in enumerate(printers):
                if printer['name'] == self.printer_config['name']:
                    printers[i] = printer_config
                    break
        else:
            # Add new printer
            # Check for duplicate names
            if any(p['name'] == printer_config['name'] for p in printers):
                messagebox.showerror("Error", "A printer with this name already exists")
                return
            
            printers.append(printer_config)
        
        self.config_manager.config['printers'] = printers
        self.config_manager.save_config()
        
        messagebox.showinfo("Success", "Printer configuration saved!")
        
        if self.callback:
            self.callback()
        
        self.dialog.destroy()


class VirtualPrinterInstaller:
    """Handles virtual printer driver installation"""
    
    @staticmethod
    def show_installation_dialog(parent):
        """Show virtual printer installation dialog"""
        dialog = tk.Toplevel(parent)
        dialog.title("Virtual Printer Installation")
        dialog.geometry("700x500")
        dialog.transient(parent)
        dialog.grab_set()
        
        # Center dialog
        dialog.update_idletasks()
        x = (parent.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (parent.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")
        
        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Title
        title_label = ttk.Label(main_frame, text="Virtual Printer Driver Installation", 
                               font=('TkDefaultFont', 14, 'bold'))
        title_label.pack(pady=(0, 20))
        
        # Create notebook for different platforms
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # Windows instructions
        VirtualPrinterInstaller.create_windows_tab(notebook)
        
        # Linux instructions
        VirtualPrinterInstaller.create_linux_tab(notebook)
        
        # macOS instructions
        VirtualPrinterInstaller.create_macos_tab(notebook)
        
        # Close button
        ttk.Button(main_frame, text="Close", command=dialog.destroy).pack(pady=(20, 0))
    
    @staticmethod
    def create_windows_tab(notebook):
        """Create Windows installation instructions"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Windows")
        
        # Scrollable text
        text_widget = scrolledtext.ScrolledText(frame, wrap=tk.WORD, height=20, width=70)
        text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        instructions = """Windows Virtual Printer Installation

METHOD 1: Using Microsoft Print to PDF (Recommended for Testing)
1. The system will automatically use "Microsoft Print to PDF" as the virtual printer
2. When applications print to this printer, our service will intercept the job
3. No additional installation required - works out of the box

METHOD 2: Custom Virtual Printer Driver (Advanced)
1. Download and install Ghostscript from: https://www.ghostscript.com/download/gsdnld.html
2. Download RedMon from: http://pages.cs.wisc.edu/~ghost/redmon/
3. Install both applications with administrator privileges

4. Add Virtual Printer:
   - Open Control Panel → Devices and Printers
   - Click "Add a printer"
   - Choose "Add a local printer"
   - Select "Use an existing port" → FILE: (Print to File)
   - Choose "Generic" manufacturer and "Generic / Text Only" driver
   - Name it "Virtual Printer System"
   - Set as default if desired

5. Configure RedMon:
   - Right-click the printer → Printer Properties
   - Go to Ports tab, click "Configure Port"
   - Set Program: Path to our virtual printer service executable
   - Set Arguments: %1 (this passes the print job file)
   - Check "Run as User"

METHOD 3: Print Support App (Windows 10/11)
1. Create a printer support app using Windows Print Support App SDK
2. Register the app with Windows printer subsystem
3. Configure print queue redirection to our service

AUTOMATIC SETUP:
Our installer can automatically configure Method 1 for you.

TESTING:
1. Start the Virtual Printer System application
2. Open any application (Tally, Notepad, etc.)
3. Print to "Microsoft Print to PDF" or "Virtual Printer System"
4. Check the Job Queue tab to see the intercepted print job
5. Configure field mapping and printer settings
6. The job will automatically process and print to your configured printer

TROUBLESHOOTING:
- Ensure the Virtual Printer System service is running
- Check Windows Event Viewer for printer-related errors
- Verify printer permissions and driver installation
- Run the application as Administrator if needed
"""
        
        text_widget.insert(tk.END, instructions)
        text_widget.config(state=tk.DISABLED)
    
    @staticmethod
    def create_linux_tab(notebook):
        """Create Linux installation instructions"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Linux")
        
        text_widget = scrolledtext.ScrolledText(frame, wrap=tk.WORD, height=20, width=70)
        text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        instructions = """Linux Virtual Printer Installation

PREREQUISITES:
1. Install CUPS (Common Unix Printing System):
   Ubuntu/Debian: sudo apt-get install cups cups-dev
   RedHat/CentOS: sudo yum install cups cups-devel
   Arch Linux: sudo pacman -S cups

2. Install Python dependencies:
   sudo pip3 install pycups

INSTALLATION STEPS:

1. Create CUPS Backend:
   sudo cp virtual_printer_backend.py /usr/lib/cups/backend/virtualprinter
   sudo chmod 755 /usr/lib/cups/backend/virtualprinter
   sudo chown root:root /usr/lib/cups/backend/virtualprinter

2. Create PPD File:
   sudo cp virtual_printer.ppd /usr/share/cups/model/
   sudo chmod 644 /usr/share/cups/model/virtual_printer.ppd

3. Add Virtual Printer:
   Method A - Command Line:
   sudo lpadmin -p "Virtual-Printer-System" -E -v virtualprinter:// -m virtual_printer.ppd -L "Virtual Printer for Template Processing"
   
   Method B - CUPS Web Interface:
   - Open browser to http://localhost:631
   - Go to Administration → Add Printer
   - Select "Virtual Printer System" from Other Network Printers
   - Configure with our PPD file

4. Set Default Printer (optional):
   sudo lpadmin -d "Virtual-Printer-System"

5. Restart CUPS:
   sudo systemctl restart cups

BACKEND SCRIPT (virtual_printer_backend.py):
The backend script handles print jobs and forwards them to our service:

#!/usr/bin/env python3
import sys
import os
import json
import requests
import tempfile

# This script receives print jobs from CUPS and forwards to our service
if len(sys.argv) < 6:
    sys.exit(1)

job_id = sys.argv[1]
user = sys.argv[2]
title = sys.argv[3]
copies = sys.argv[4]
options = sys.argv[5]
filename = sys.argv[6] if len(sys.argv) > 6 else None

# Read print data
if filename:
    with open(filename, 'rb') as f:
        print_data = f.read()
else:
    print_data = sys.stdin.buffer.read()

# Send to Virtual Printer Service
service_url = "http://localhost:8888/print-job"
try:
    response = requests.post(service_url, json={
        'job_id': job_id,
        'user': user,
        'title': title,
        'copies': copies,
        'options': options,
        'data': print_data.decode('utf-8', errors='ignore')
    })
    if response.status_code == 200:
        sys.exit(0)
    else:
        sys.exit(1)
except:
    sys.exit(1)

PPD FILE (virtual_printer.ppd):
Our service includes a pre-configured PPD file for CUPS integration.

TESTING:
1. Start Virtual Printer System: python3 virtual_printer_main.py
2. Test printing: echo "Test print" | lp -d "Virtual-Printer-System"
3. Check the job queue in the GUI application

TROUBLESHOOTING:
- Check CUPS error logs: sudo tail -f /var/log/cups/error_log
- Verify printer status: lpstat -p
- Test backend directly: echo "test" | /usr/lib/cups/backend/virtualprinter
- Ensure our service is listening on port 8888
"""
        
        text_widget.insert(tk.END, instructions)
        text_widget.config(state=tk.DISABLED)
    
    @staticmethod
    def create_macos_tab(notebook):
        """Create macOS installation instructions"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="macOS")
        
        text_widget = scrolledtext.ScrolledText(frame, wrap=tk.WORD, height=20, width=70)
        text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        instructions = """macOS Virtual Printer Installation

PREREQUISITES:
1. Install Xcode Command Line Tools:
   xcode-select --install

2. Install Homebrew (if not already installed):
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

3. Install CUPS development headers:
   brew install cups

INSTALLATION STEPS:

1. Create CUPS Backend:
   sudo cp virtual_printer_backend.py /usr/libexec/cups/backend/virtualprinter
   sudo chmod 755 /usr/libexec/cups/backend/virtualprinter
   sudo chown root:wheel /usr/libexec/cups/backend/virtualprinter

2. Create PPD File:
   sudo cp virtual_printer.ppd /usr/share/cups/model/
   sudo chmod 644 /usr/share/cups/model/virtual_printer.ppd

3. Add Virtual Printer:
   Method A - Command Line:
   sudo lpadmin -p "Virtual-Printer-System" -E -v virtualprinter:// -m virtual_printer.ppd -L "Virtual Printer for Template Processing"
   
   Method B - System Preferences:
   - Open System Preferences → Printers & Scanners
   - Click the "+" button to add printer
   - Select "IP" tab
   - Protocol: Other
   - Address: virtualprinter://
   - Use: Select Software → virtual_printer.ppd

4. Enable CUPS Web Interface (optional):
   sudo cupsctl WebInterface=yes
   - Access via http://localhost:631

5. Restart CUPS:
   sudo launchctl unload /System/Library/LaunchDaemons/org.cups.cupsd.plist
   sudo launchctl load /System/Library/LaunchDaemons/org.cups.cupsd.plist

SECURITY CONSIDERATIONS:
macOS has strict security policies. You may need to:

1. Disable SIP temporarily for installation:
   - Reboot holding Cmd+R (Recovery Mode)
   - Open Terminal: csrutil disable
   - Reboot normally, install, then re-enable SIP

2. Grant Full Disk Access:
   - System Preferences → Security & Privacy → Privacy
   - Add Virtual Printer System to "Full Disk Access"

3. Allow unsigned executables:
   - System Preferences → Security & Privacy → General
   - Allow apps downloaded from "Anywhere" (or sign the backend script)

ALTERNATIVE METHOD - Using PDF Services:
1. Create an Automator Service:
   - Open Automator
   - Create new "Print Plugin"
   - Add "Run Shell Script" action
   - Script: curl -X POST -d @- http://localhost:8888/print-job
   - Save as "Virtual Printer Service"

2. The service will appear in print dialogs under "PDF" button

TESTING:
1. Start Virtual Printer System application
2. Print from any application
3. Select "Virtual-Printer-System" from printer list
4. Monitor the job queue in our GUI

TROUBLESHOOTING:
- Check Console app for CUPS errors
- Verify printer status: lpstat -p
- Test backend: echo "test" | /usr/libexec/cups/backend/virtualprinter
- Check system logs: log show --predicate 'subsystem == "com.apple.cups"' --last 1h
"""
        
        text_widget.insert(tk.END, instructions)
        text_widget.config(state=tk.DISABLED)


class VirtualPrinterServer:
    """HTTP server to receive print jobs from virtual printer driver"""
    
    def __init__(self, service: VirtualPrinterService, port: int = 8888):
        self.service = service
        self.port = port
        self.server_thread = None
        self.running = False
    
    def start(self):
        """Start the HTTP server"""
        if not self.running:
            self.running = True
            self.server_thread = threading.Thread(target=self._run_server, daemon=True)
            self.server_thread.start()
    
    def stop(self):
        """Stop the HTTP server"""
        self.running = False
    
    def _run_server(self):
        """Run the HTTP server"""
        try:
            from http.server import HTTPServer, BaseHTTPRequestHandler
            import urllib.parse
            
            class PrintJobHandler(BaseHTTPRequestHandler):
                def do_POST(self):
                    if self.path == '/print-job':
                        self.handle_print_job()
                    else:
                        self.send_response(404)
                        self.end_headers()
                
                def handle_print_job(self):
                    try:
                        content_length = int(self.headers['Content-Length'])
                        post_data = self.rfile.read(content_length)
                        
                        # Parse JSON data
                        data = json.loads(post_data.decode('utf-8'))
                        
                        # Create a print job from the received data
                        # This is a simplified version - real implementation would need
                        # more sophisticated parsing of the print job data
                        
                        print_data = {
                            'job_id': data.get('job_id'),
                            'user': data.get('user'),
                            'title': data.get('title'),
                            'raw_data': data.get('data')
                        }
                        
                        # For demo purposes, use default template and printer
                        templates = self.server.service.templates
                        if templates:
                            template_id = templates[0]['templateID']
                            
                            # Basic mapping for demo
                            mapped_data = {
                                'invoice_number': f"INV-{data.get('job_id', '001')}",
                                'invoice_date': datetime.now().strftime('%Y-%m-%d'),
                                'client_name': data.get('user', 'Unknown'),
                                'total_amount': '0.00'
                            }
                            
                            # Use first available printer
                            printers = self.server.service.config.config.get('printers', [])
                            if printers:
                                printer_config = printers[0]
                                
                                # Create job
                                job_id = self.server.service.create_print_job(
                                    template_id, print_data, mapped_data, printer_config
                                )
                                
                                self.send_response(200)
                                self.send_header('Content-type', 'application/json')
                                self.end_headers()
                                self.wfile.write(json.dumps({'job_id': job_id}).encode())
                            else:
                                self.send_response(400)
                                self.end_headers()
                                self.wfile.write(b'No printers configured')
                        else:
                            self.send_response(400)
                            self.end_headers()
                            self.wfile.write(b'No templates available')
                            
                    except Exception as e:
                        print(f"Error handling print job: {e}")
                        self.send_response(500)
                        self.end_headers()
                        self.wfile.write(str(e).encode())
                
                def log_message(self, format, *args):
                    # Suppress default logging
                    pass
            
            # Set reference to service
            PrintJobHandler.server = self
            
            server = HTTPServer(('localhost', self.port), PrintJobHandler)
            print(f"Virtual Printer Server started on port {self.port}")
            
            while self.running:
                server.handle_request()
                
        except Exception as e:
            print(f"Server error: {e}")

import socket

class RawPrinterServer:
    """Raw socket server to receive print jobs (port 9100, like a network printer)"""

    def __init__(self, service: VirtualPrinterService, host="0.0.0.0", port=9100):
        self.service = service
        self.host = host
        self.port = port
        self.server_thread = None
        self.running = False

    def start(self):
        """Start the RAW printer server"""
        if not self.running:
            self.running = True
            self.server_thread = threading.Thread(target=self._run_server, daemon=True)
            self.server_thread.start()
            print(f"Raw Printer Server started on {self.host}:{self.port}")

    def stop(self):
        """Stop the server"""
        self.running = False

    def _run_server(self):
        """Accept RAW socket connections like a network printer"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((self.host, self.port))
            s.listen(5)
            while self.running:
                try:
                    conn, addr = s.accept()
                    threading.Thread(target=self._handle_client, args=(conn, addr), daemon=True).start()
                except Exception as e:
                    print(f"Socket error: {e}")

    def _handle_client(self, conn, addr):
        """Handle a single print job connection"""
        print(f"Connection from {addr}")
        data = b""
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                data += chunk
        finally:
            conn.close()

        if not data:
            return

        # Save raw job for debugging
        temp_dir = Path(tempfile.gettempdir()) / "virtual_printer"
        temp_dir.mkdir(exist_ok=True)
        job_file = temp_dir / f"rawjob_{int(time.time())}.prn"
        with open(job_file, "wb") as f:
            f.write(data)
        print(f"Received RAW job, saved to {job_file}")

        # Try to classify data (text, PDF, other)
        text_preview = data[:8].decode("latin1", errors="ignore")
        if text_preview.startswith("%PDF"):
            job_type = "pdf"
        else:
            job_type = "text"

        # Prepare print_data
        if job_type == "pdf":
            print_data = {"pdf_file": str(job_file)}
            mapped_data = {}
        else:
            try:
                text_content = data.decode("utf-8", errors="replace")
            except Exception:
                text_content = repr(data[:200])  # fallback preview
            print_data = {"raw_text": text_content}
            mapped_data = {"body_text": text_content[:1000]}  # feed into template

        # Use first available template & printer
        templates = self.service.templates
        printers = self.service.config.config.get("printers", [])
        if templates and printers:
            template_id = templates[0]["templateID"]
            printer_config = printers[0]

            job_id = self.service.create_print_job(
                template_id,
                print_data,
                mapped_data,
                printer_config,
            )
            print(f"Queued RAW job {job_id} ({job_type})")
        else:
            print("No templates or printers available to process RAW job")



def main():
    """Main entry point"""
    print("Starting Virtual Printer System...")
    
    # Check for required dependencies
    missing_deps = []
    
    if not WIN32_AVAILABLE and platform.system() == "Windows":
        missing_deps.append("pywin32 (pip install pywin32)")
    
    if not ESCPOS_AVAILABLE:
        print("Warning: python-escpos not available. Thermal printing will be limited.")
        print("Install with: pip install python-escpos")
    
    if not REPORTLAB_AVAILABLE:
        print("Warning: reportlab not available. Test PDF generation will be limited.")
        print("Install with: pip install reportlab")
    
    if missing_deps:
        print("Missing dependencies:")
        for dep in missing_deps:
            print(f"  - {dep}")
        print()
    
    try:
        # Create and run GUI
        app = VirtualPrinterGUI()
        
        # Start HTTP server for receiving print jobs
        server = VirtualPrinterServer(app.service)
        server.start()
        raw_server = RawPrinterServer(app.service)
        raw_server.start()        
        print("Virtual Printer System ready!")
        print("- GUI interface started")
        print("- Background service running")
        print("- HTTP server listening on port 8888")
        print("- Configure templates and printers before use")
        print("- Raw tcp listener started")

        app.run()
        
    except KeyboardInterrupt:
        print("\nShutting down...")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("Virtual Printer System stopped.")


if __name__ == "__main__":
    main() 