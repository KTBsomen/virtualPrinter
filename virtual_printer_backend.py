#!/usr/bin/env python3
"""
Virtual Printer CUPS Backend
This script receives print jobs from CUPS and forwards them to the Virtual Printer Service
Place this file in /usr/lib/cups/backend/ (Linux) or /usr/libexec/cups/backend/ (macOS)
"""

import sys
import os
import json
import requests
import tempfile
import time
from datetime import datetime

def log_message(message):
    """Log message to CUPS error log"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open("/tmp/virtualprinter.log", "a") as f:
        f.write(f"{timestamp} - {message}\n")

def main():
    """Main backend function"""
    try:
        # CUPS backend discovery mode
        if len(sys.argv) == 1:
            # Backend discovery - return printer URI and description
            print("network virtualprinter \"Unknown\" \"Virtual Printer System\"")
            sys.exit(0)
        
        # Print job processing
        if len(sys.argv) < 6:
            log_message(f"Invalid arguments: {sys.argv}")
            sys.exit(1)
        
        # Extract CUPS job information
        job_id = sys.argv[1]
        user = sys.argv[2]
        title = sys.argv[3]
        copies = int(sys.argv[4])
        options = sys.argv[5]
        filename = sys.argv[6] if len(sys.argv) > 6 else None
        
        log_message(f"Processing job {job_id} for user {user}, title: {title}")
        
        # Read print data
        if filename and filename != "-":
            with open(filename, 'rb') as f:
                print_data = f.read()
        else:
            print_data = sys.stdin.buffer.read()
        
        # Parse CUPS options
        parsed_options = {}
        if options:
            for option in options.split():
                if '=' in option:
                    key, value = option.split('=', 1)
                    parsed_options[key] = value
        
        # Prepare data for Virtual Printer Service
        job_data = {
            'job_id': job_id,
            'user': user,
            'title': title,
            'copies': copies,
            'options': parsed_options,
            'timestamp': datetime.now().isoformat(),
            'data_size': len(print_data),
            'data': print_data.decode('utf-8', errors='replace')[:10000]  # Limit size
        }
        
        # Send to Virtual Printer Service
        service_url = "http://localhost:8888/print-job"
        
        try:
            response = requests.post(
                service_url, 
                json=job_data,
                timeout=30,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 200:
                result = response.json()
                log_message(f"Job {job_id} accepted by service: {result.get('job_id')}")
                sys.exit(0)
            else:
                log_message(f"Service rejected job {job_id}: {response.status_code} - {response.text}")
                sys.exit(1)
                
        except requests.exceptions.ConnectionError:
            log_message(f"Cannot connect to Virtual Printer Service on {service_url}")
            sys.exit(1)
        except requests.exceptions.Timeout:
            log_message(f"Timeout connecting to Virtual Printer Service")
            sys.exit(1)
        except Exception as e:
            log_message(f"Error sending job to service: {e}")
            sys.exit(1)
    
    except Exception as e:
        log_message(f"Backend error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
