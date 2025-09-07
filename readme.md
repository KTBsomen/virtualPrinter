# Virtual Printer System

A comprehensive cross-platform virtual printer middleware that acts as a bridge between applications (like Tally) and physical/thermal printers, with server-based PDF generation and template processing.

## Features

### Core Functionality
- **Cross-platform virtual printer driver** (Windows, Linux, macOS)
- **Template-based PDF generation** with server API integration
- **Offline field mapping** with pre-defined templates
- **Multiple printer support**: Physical, Thermal (ESC/POS, ZPL, TSPL), Save PDF
- **Job queue management** with real-time status tracking
- **Field mapping interface** for template customization
- **Automatic retry mechanism** for failed jobs
- **Configuration management** with persistent settings

### Printer Types Supported
- **Physical Printers**: Standard laser/inkjet printers via OS print system
- **Thermal Printers**: 
  - ESC/POS (network, USB, serial)
  - ZPL (Zebra Label Printers)
  - TSPL (TSC Label Printers)
- **PDF Export**: Save to local filesystem

### Integration
- **Server API**: Template fetching and PDF generation
- **Tally Integration**: Direct print job interception
- **Cross-platform**: Windows, Linux, macOS support
- **Background Service**: Runs as system service/daemon

## Architecture

```
Application (Tally, etc.)
          ↓
Virtual Printer Driver
          ↓
Local Virtual Printer Service
    ↓                    ↓
Field Mapping      →    Server API
    ↓                    ↓
Job Queue         ←    PDF Generation
    ↓
Physical/Thermal Printers
```

## Quick Start

### 1. Installation

```bash
# Clone the repository
git clone https://github.com/your-repo/virtual-printer-system.git
cd virtual-printer-system

# Install dependencies
pip install -r requirements.txt

# Run the installer
python install.py
```

### 2. Configuration

1. **Start the application**:
   ```bash
   python virtual_printer_main.py
   ```

2. **Configure API settings**:
   - Go to Configuration → API Settings
   - Set API Base URL: `http://localhost:3000`
   - Enter your API key
   - Test connection

3. **Add printers**:
   - Go to Configuration → Printers
   - Add your physical/thermal printers
   - Test print functionality

4. **Refresh templates**:
   - Go to Create Print Job tab
   - Click "Refresh Templates"
   - Configure field mappings

### 3. Usage

1. **Print from any application** (e.g., Tally)
2. **Select "Virtual Printer System"** as the printer
3. **The system will**:
   - Intercept the print job
   - Display field mapping interface
   - Send mapped data to server for PDF generation
   - Automatically print to configured printer

## Installation Guide

### Windows

#### Automatic Installation
```bash
# Run as Administrator
python install.py
```

#### Manual Installation
1. Install dependencies: `pip install -r requirements.txt`
2. Install pywin32: `pip install pywin32`
3. Run the application: `python virtual_printer_main.py`
4. Add "Microsoft Print to PDF" as virtual printer
5. Configure printer redirection in application settings

### Linux

#### Prerequisites
```bash
# Ubuntu/Debian
sudo apt-get install cups cups-dev python3-dev

# CentOS/RHEL
sudo yum install cups cups-devel python3-devel

# Arch Linux
sudo pacman -S cups python
```

#### Installation
```bash
# Run as root
sudo python install.py
```

This will:
- Install CUPS backend script
- Add PPD file
- Create "Virtual-Printer-System" printer
- Set up systemd service

#### Manual Setup
```bash
# Copy backend script
sudo cp virtual_printer_backend.py /usr/lib/cups/backend/virtualprinter
sudo chmod 755 /usr/lib/cups/backend/virtualprinter

# Copy PPD file
sudo cp virtual_printer.ppd /usr/share/cups/model/

# Add printer
sudo lpadmin -p "Virtual-Printer-System" -E -v virtualprinter:// \
  -m virtual_printer.ppd -L "Virtual Printer for Template Processing"

# Start service
sudo systemctl start virtual-printer
sudo systemctl enable virtual-printer
```

### macOS

#### Prerequisites
```bash
# Install Homebrew
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install CUPS development headers
brew install cups
```

#### Installation
```bash
# Run as root
sudo python install.py
```

This will:
- Install CUPS backend (to /usr/libexec/cups/backend/)
- Add PPD file
- Create Launch Daemon
- Add virtual printer to system

## Configuration

### API Settings

The system connects to your PDF generation server:

```json
{
  "api_base_url": "http://localhost:3000",
  "api_key": "your-api-key-here",
  "poll_interval": 2,
  "max_retries": 3
}
```

### Printer Configuration

Example printer configurations:

#### Physical Printer
```json
{
  "name": "Office Laser Printer",
  "type": "Physical",
  "connection": "HP LaserJet Pro",
  "enabled": true
}
```

#### Thermal ESC/POS Printer
```json
{
  "name": "Receipt Printer",
  "type": "Thermal ESC/POS",
  "connection": "192.168.1.100:9100",
  "enabled": true
}
```

#### ZPL Label Printer
```json
{
  "name": "Zebra Label Printer",
  "type": "Thermal ZPL",
  "connection": "192.168.1.101:9100",
  "enabled": true
}
```

#### PDF Save
```json
{
  "name": "Save to PDF",
  "type": "Save PDF",
  "connection": "/home/user/PrintedPDFs",
  "enabled": true
}
```

### Template Field Mapping

Map application fields to template placeholders:

```json
{
  "invoice_number": "document.number",
  "invoice_date": "document.date",
  "customer_name": "customer.name",
  "customer_address": "customer.address",
  "list.item_name": "items[*].description",
  "list.quantity": "items[*].qty",
  "list.unit_price": "items[*].price"
}
```

## API Integration

### Server Endpoints

The system expects these server endpoints:

#### Get Templates
```http
GET /get/my/templates?limit=50&cursor=optional
Authorization: Bearer your-api-key

Response:
{
  "results": [
    {
      "templateID": "68a443b398a04e2177db9f27",
      "name": "Invoice Template",
      "preview_image": "https://...",
      "variables": {
        "variables": {
          "invoice_number": "",
          "date": "",
          "customer_name": ""
        },
        "lists": {
          "items": ["name", "quantity", "price", "total"]
        }
      }
    }
  ]
}
```

#### Generate PDF
```http
POST /generate/pdf
Content-Type: application/json
Authorization: Bearer your-api-key

{
  "data": {
    "templateID": "68a443b398a04e2177db9f27",
    "invoice_number": "INV-001",
    "date": "2024-01-15",
    "customer_name": "John Doe",
    "list": [
      {
        "name": "Product A",
        "quantity": "2",
        "price": "100.00",
        "total": "200.00"
      }
    ]
  }
}

Response:
{
  "job_id": "job_12345",
  "status": "processing"
}
```

#### Job Status (Optional)
```http
GET /job-status/{job_id}
Authorization: Bearer your-api-key

Response:
{
  "status": "completed",
  "pdf_url": "https://s3.amazonaws.com/bucket/job_12345.pdf"
}
```

## Usage Examples

### Basic Print Job Creation

```python
from virtual_printer_main import VirtualPrinterGUI

# Start the application
app = VirtualPrinterGUI()
app.run()
```

### Programmatic Job Creation

```python
from virtual_printer_main import VirtualPrinterService, ConfigManager

# Initialize service
config = ConfigManager()
service = VirtualPrinterService(config)
service.start()

# Create print job
template_id = "68a443b398a04e2177db9f27"
print_data = {
    "invoice_number": "INV-001",
    "customer_name": "John Doe",
    "items": [{"name": "Product A", "price": "100.00"}]
}

mapped_data = {
    "invoice_number": "INV-001",
    "customer_name": "John Doe",
    "list": [{"name": "Product A", "price": "100.00"}]
}

printer_config = {
    "name": "Office Printer",
    "type": "Physical",
    "connection": "HP LaserJet Pro"
}

job_id = service.create_print_job(template_id, print_data, mapped_data, printer_config)
print(f"Created job: {job_id}")
```

### Field Mapping Example

```python
# Input data from Tally
tally_data = {
    "document": {
        "number": "INV-001",
        "date": "2024-01-15"
    },
    "customer": {
        "name": "John Doe",
        "address": "123 Main St"
    },
    "items": [
        {"description": "Product A", "qty": 2, "price": 50.00},
        {"description": "Product B", "qty": 1, "price": 100.00}
    ]
}

# Field mapping configuration
mapping = {
    "invoice_number": "document.number",
    "invoice_date": "document.date",
    "customer_name": "customer.name",
    "customer_address": "customer.address",
    "list.item_name": "items[*].description",
    "list.quantity": "items[*].qty",
    "list.unit_price": "items[*].price"
}

# Apply mapping
mapped_data = apply_field_mapping(tally_data, mapping)
```

## Troubleshooting

### Common Issues

#### Virtual Printer Not Visible
- **Windows**: Check if "Microsoft Print to PDF" is available
- **Linux/macOS**: Verify CUPS service is running: `systemctl status cups`
- **All platforms**: Ensure the application is running with proper permissions

#### Print Jobs Not Processing
1. Check API configuration and connectivity
2. Verify templates are loaded: Configuration → Templates
3. Check job queue for error messages
4. Review application logs

#### Printer Connection Issues
- **Physical Printers**: Test direct printing from OS
- **Thermal Printers**: Verify IP address and port accessibility
- **Network Issues**: Check firewall settings and network connectivity

#### Template Mapping Problems
1. Verify field names match template variables exactly
2. Check JSON path syntax in field mappings
3. Test with sample data using "Load Sample Data" button
4. Review server response for template structure

### Debug Mode

Enable debug logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

Or set environment variable:
```bash
export VIRTUAL_PRINTER_DEBUG=1
python virtual_printer_main.py
```

### Log Locations

- **Windows**: `%USERPROFILE%\.virtual_printer\logs\`
- **Linux**: `/var/log/virtual-printer/` or `~/.virtual_printer/logs/`
- **macOS**: `/var/log/virtual-printer.log`

## Development

### Project Structure

```
virtual-printer-system/
├── virtual_printer_main.py      # Main application
├── virtual_printer_backend.py   # CUPS backend script
├── virtual_printer.ppd         # CUPS printer definition
├── install.py                  # Cross-platform installer
├── requirements.txt            # Python dependencies
├── README.md                   # This file
└── examples/
    ├── sample_templates.json   # Example templates
    ├── sample_mappings.json    # Example field mappings
    └── test_print_job.py      # Test script
```

### Running Tests

```bash
# Install test dependencies
pip install pytest

# Run tests
pytest tests/

# Run specific test
pytest tests/test_printer_manager.py
```

### Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature-name`
3. Make changes and add tests
4. Run tests: `pytest`
5. Commit changes: `git commit -am "Add feature"`
6. Push to branch: `git push origin feature-name`
7. Create Pull Request

## License

This project is licensed under the MIT License. See LICENSE file for details.

## Support

### Getting Help

1. **Documentation**: Check this README and inline code comments
2. **Issues**: Open a GitHub issue for bugs or feature requests
3. **Discussions**: Use GitHub Discussions for questions
4. **Community**: Join our Discord server for real-time help

### Commercial Support

For commercial installations and enterprise support:
- Email: support@virtualprinter.com
- Website: https://virtualprinter.com/support
- Phone: +1-xxx-xxx-xxxx

## Changelog

### Version 1.0.0
- Initial release
- Cross-platform virtual printer support
- Template-based PDF generation
- Multiple printer type support
- GUI configuration interface
- Job queue management
- Field mapping system

### Version 1.1.0 (Planned)
- Enhanced thermal printer support
- Batch processing capabilities
- Advanced template editor
- REST API for external integration
- Performance optimizations

## Roadmap

### Short Term (Next 3 months)
- [ ] Enhanced error handling and logging
- [ ] Improved thermal printer compatibility
- [ ] Template editor interface
- [ ] Bulk job processing
- [ ] Performance optimizations

### Medium Term (3-6 months)  
- [ ] REST API for external integration
- [ ] Web-based configuration interface
- [ ] Cloud template synchronization
- [ ] Advanced reporting and analytics
- [ ] Multi-tenant support

### Long Term (6+ months)
- [ ] Mobile app for monitoring
- [ ] Machine learning for field detection
- [ ] Integration with popular ERP systems
- [ ] Enterprise management console
- [ ] SaaS offering

## Acknowledgments

- **CUPS** project for Unix printing system
- **Python** community for excellent libraries
- **Tkinter** for cross-platform GUI framework
- **Contributors** and **testers** who helped make this project possible

---

**Virtual Printer System** - Bridging the gap between applications and printers with intelligent template processing.