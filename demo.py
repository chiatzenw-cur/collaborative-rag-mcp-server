from server import create_tenant, upload_document, query
from server import CreateTenantParams, UploadParams, QueryParams
import base64, json

# Create demo content with 3 sentences
demo_content = """The capital of France is Paris.
The largest planet in our solar system is Jupiter.
The fastest land animal is the cheetah."""

print("=== Collaborative RAG MCP Server Demo ===\n")

# 1. Create a tenant
print("1. Creating tenant...")
res = create_tenant(CreateTenantParams(name="demo-tenant"))
tenant_name = json.loads(res.content[0].text)["tenant_name"]
print(f"   Created tenant: {tenant_name}\n")

# 2. Upload the demo document
print("2. Uploading demo document...")
# Convert content to base64
b64_content = base64.b64encode(demo_content.encode('utf-8')).decode()

res2 = upload_document(UploadParams(
    tenant_id=tenant_name,
    filename="demo_facts.txt",
    mime_type="text/plain",
    base64=b64_content
))

upload_result = json.loads(res2.content[0].text)
print(f"   Document uploaded successfully!")
print(f"   Document ID: {upload_result['document_id']}")
print(f"   Number of chunks created: {upload_result['chunks']}\n")

# 3. Query the document
print("3. Querying the document...")
questions = [
    "What is the capital of France?",
    "Which planet is the largest in our solar system?",
    "What is the fastest land animal?"
]

for i, question in enumerate(questions, 1):
    print(f"\n   Question {i}: {question}")
    
    res3 = query(QueryParams(
        tenant_id=tenant_name,
        question=question,
        top_k=3
    ))
    
    result = json.loads(res3.content[0].text)
    print(f"   Answer: {result['answer']}")
    print(f"   Sources used: {len(result['sources'])} chunks")

print("\n=== Demo completed successfully! ===")
