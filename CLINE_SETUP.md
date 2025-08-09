# Quick Setup Guide for Cline

This guide will help you set up the Collaborative RAG MCP Server to work with Cline.

## 🚀 Quick Start

### 1. Install the Server

```bash
# Clone or download this repository
git clone <repository-url>
cd collaborative-rag-mcp-server

# Run the installation script
python install.py
```

The installer will:
- Check Python installation
- Install all dependencies
- Help you set up your OpenAI API key
- Test the server

### 2. Configure Cline

#### Option A: Copy Configuration File
1. Copy `cline-config-example.json` to your Cline configuration directory
2. Update the `cwd` path to point to your installation directory
3. Update the `OPENAI_API_KEY` with your actual API key

#### Option B: Manual Configuration
Add this to your Cline MCP configuration:

```json
{
  "mcpServers": {
    "collaborative-rag": {
      "command": "python",
      "args": ["server.py"],
      "cwd": "/absolute/path/to/collaborative-rag-mcp-server",
      "env": {
        "OPENAI_API_KEY": "your_openai_api_key_here"
      }
    }
  }
}
```

### 3. Restart Cline

Restart Cline to load the new MCP server.

### 4. Test the Integration

In a Cline conversation, you can now use these tools:

```
@create_tenant name="my-project"
```

```
@upload_document tenant_id="my-project" filename="document.pdf" path="/path/to/document.pdf"
```

```
@query tenant_id="my-project" question="What is this document about?"
```

## 🛠️ Available Tools

| Tool | Description | Example Usage |
|------|-------------|---------------|
| `create_tenant` | Create a new tenant for document isolation | `@create_tenant name="project1"` |
| `upload_document` | Upload documents (PDF, DOCX, TXT) | `@upload_document tenant_id="..." filename="doc.pdf" path="/path/to/doc.pdf"` |
| `query` | Ask questions about uploaded documents | `@query tenant_id="..." question="What are the main points?"` |
| `list_documents` | List all documents for a tenant | `@list_documents tenant_id="..."` |

## 📚 Resources

You can also access resources directly:
- `rag://{tenant_id}/documents` - List of documents
- `rag://{tenant_id}/doc/{document_id}` - Document chunks

## 🔧 Troubleshooting

### Server Not Starting
- Check that Python is installed and in your PATH
- Verify all dependencies are installed: `pip install -r requirements.txt`
- Make sure your OpenAI API key is set in the `.env` file

### Import Errors
- Run `python install.py` to check for missing dependencies
- Ensure you're using Python 3.8 or higher

### API Errors
- Verify your OpenAI API key is valid and has sufficient credits
- Check that the `.env` file is in the same directory as `server.py`

## 💡 Tips

1. **Multi-tenant Usage**: Create separate tenants for different projects to keep documents isolated
2. **Document Formats**: The server supports PDF, DOCX, and plain text files
3. **Chunk Size**: Documents are automatically split into chunks for better retrieval
4. **Vector Search**: Uses OpenAI embeddings for semantic similarity search

## 🎯 Example Workflow

1. Create a tenant: `@create_tenant name="research-project"`
2. Upload documents: `@upload_document tenant_id="research-project" filename="paper1.pdf" path="/path/to/paper1.pdf"`
3. Ask questions: `@query tenant_id="research-project" question="What are the key findings?"`
4. Get more documents: `@list_documents tenant_id="research-project"`

Happy RAG-ing with Cline! 🚀
