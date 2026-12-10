# save as detailed_jaeger_test.py
import requests
import sys

def test_jaeger_endpoint(url):
    try:
        print(f"Testing: {url}")
        response = requests.get(url)
        print(f"Status code: {response.status_code}")
        print(f"Content type: {response.headers.get('Content-Type')}")
        print(f"Response length: {len(response.text)}")
        
        if len(response.text) < 100:
            print(f"Full response: {repr(response.text)}")
        else:
            print(f"First 100 chars: {repr(response.text[:100])}")
            
        try:
            data = response.json()
            print("Successfully parsed JSON")
            return True
        except Exception as e:
            print(f"JSON parse error: {e}")
            return False
    except Exception as e:
        print(f"Request error: {e}")
        return False

# Main script
print("Detailed Jaeger API Test")
print("=======================")

# List of endpoints to test
endpoints = [
    "http://localhost:16686/",
    "http://localhost:16686/api/services",
    "http://localhost:16686/api/traces?service=tools.descartes.teastore.webui&limit=10",
    "http://localhost:16686/jaeger/api/services", # Some installations use this path
    "http://localhost:16686/jaeger/api/traces?service=tools.descartes.teastore.webui&limit=10"
]

success = False
for endpoint in endpoints:
    print("\n" + "="*50)
    result = test_jaeger_endpoint(endpoint)
    if result:
        success = True
        print(f"SUCCESS: {endpoint} works correctly!")

if not success:
    print("\nAll endpoints failed. This suggests one of these issues:")
    print("1. Jaeger API is not accessible from your Python environment")
    print("2. Jaeger is running but the API endpoints are different")
    print("3. Jaeger is returning non-JSON responses")
    print("\nPlease check these possibilities:")
    print("- Can you access Jaeger UI in your browser at http://localhost:16686?")
    print("- If you're using a proxy/port-forwarding, is it configured correctly?")
    print("- Is there any authentication required for the Jaeger API?")