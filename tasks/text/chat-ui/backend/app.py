
from flask import Flask, request, jsonify, stream_with_context, Response
from flask_cors import CORS
import requests
from sentence_transformers import SentenceTransformer

app = Flask(__name__)
CORS(app)
model = SentenceTransformer('BAAI/bge-base-en-v1.5')

@app.route('/api/retrieval', methods=['POST'])
def retrieval():
    user_text = request.json.get("text", "")
    p_embeddings = model.encode(user_text,normalize_embeddings=True)

    try:
        # Requesting from your internal retrieval service
        resp = requests.post("http://localhost:7000/v1/retrieval", json={"embedding": p_embeddings.tolist()}, timeout=5)
        raw_data = resp.json()
        
        # Capture top 3 documents
        docs = raw_data.get("retrieved_docs", [])[:3]
        
        # Combine text for the LLM context
        combined_text = "\n".join([d["text"] for d in docs])
        
        # Return both the full text for LLM and the list for the UI Table
        return jsonify({
            "result": combined_text, 
            "docs": docs 
        })
    except Exception as e:
        return jsonify({"result": f"Error: {str(e)}", "docs": []})

@app.route('/api/vllm', methods=['POST'])
def vllm():
    data = request.json
    context = data.get('context', '')
    user_query = data.get('query', '')
    
    # System prompt for formatting
    base_prompt = "You are a helpful assistant (Dont give respose/output on what you dont find in context as per user question). Use the following context to answer in a formatted way (proper spacing, line changes, bullets) with bold keywords."
    
    full_prompt = (
        f"CONTEXT: {context}\n\n"
        f"QUESTION: {user_query}"
    )

    def generate():
        with requests.post("http://localhost:8070/v1/chat/completions", 
                           json={
                               "model": "meta-llama/Llama-3.1-8B-Instruct", 
                               "messages": [
                                   {"role": "system", "content": base_prompt},
                                   {"role": "user", "content": full_prompt}
                               ],
                               "stream": True
                           }, 
                           stream=True) as r:
            for line in r.iter_lines():
                if line:
                    yield f"{line.decode('utf-8')}\n\n"

    return Response(stream_with_context(generate()), mimetype='text/event-stream')

if __name__ == '__main__':
    app.run(port=5431, debug=True)