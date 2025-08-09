#!/usr/bin/env python3
"""
Installation script for Collaborative RAG MCP Server
"""
import os
import subprocess
import sys
from pathlib import Path

def run_command(cmd, description):
    """Run a command and handle errors"""
    print(f"🔄 {description}...")
    try:
        result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed: {e.stderr}")
        return False

def main():
    print("🚀 Installing Collaborative RAG MCP Server")
    print("=" * 50)
    
    # Check if Python is available
    if not run_command("python --version", "Checking Python installation"):
        print("❌ Python is not installed or not in PATH")
        sys.exit(1)
    
    # Install dependencies
    if not run_command("pip install -r requirements.txt", "Installing Python dependencies"):
        print("❌ Failed to install dependencies")
        sys.exit(1)
    
    # Check if .env exists
    env_file = Path(".env")
    if not env_file.exists():
        print("⚠️  .env file not found")
        api_key = input("Please enter your OpenAI API key (or press Enter to skip): ").strip()
        if api_key:
            with open(".env", "w") as f:
                f.write(f"OPENAI_API_KEY={api_key}\n")
            print("✅ Created .env file with API key")
        else:
            print("⚠️  You'll need to create a .env file with your OpenAI API key later")
    else:
        print("✅ .env file already exists")
    
    # Test the server
    print("\n🧪 Testing the server...")
    if run_command("python -c \"from server import create_tenant; print('Server imports successfully')\"", "Testing server imports"):
        print("✅ Server is ready to use!")
    else:
        print("❌ Server test failed")
        sys.exit(1)
    
    print("\n🎉 Installation completed successfully!")
    print("\nNext steps:")
    print("1. Make sure your OpenAI API key is set in the .env file")
    print("2. Run 'python demo.py' to test the system")
    print("3. Add this server to your Cline MCP configuration")
    print("4. Use the tools in your Cline conversations!")

if __name__ == "__main__":
    main()
