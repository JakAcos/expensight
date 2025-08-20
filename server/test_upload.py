import requests
import os

# API endpoint
API_URL = "http://localhost:8080"

def test_single_upload(file_path, folder="uploads"):
    """Test single file upload"""
    if not os.path.exists(file_path):
        print(f"File {file_path} does not exist")
        return
    
    with open(file_path, 'rb') as f:
        files = {'file': f}
        data = {'folder': folder}
        
        response = requests.post(f"{API_URL}/upload", files=files, data=data)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")

def test_multiple_upload(file_paths, folder="uploads"):
    """Test multiple file upload"""
    files = []
    for file_path in file_paths:
        if os.path.exists(file_path):
            files.append(('files', open(file_path, 'rb')))
        else:
            print(f"File {file_path} does not exist")
    
    if not files:
        print("No valid files to upload")
        return
    
    data = {'folder': folder}
    
    try:
        response = requests.post(f"{API_URL}/upload/multiple", files=files, data=data)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
    finally:
        # Close all file handles
        for _, file_handle in files:
            file_handle.close()

def test_health_check():
    """Test health check endpoint"""
    response = requests.get(f"{API_URL}/health")
    print(f"Health Check - Status Code: {response.status_code}")
    print(f"Response: {response.json()}")

if __name__ == "__main__":
    # Test health check
   # print("=== Health Check ===")
   # test_health_check()
    
    # Example usage - replace with actual file paths
    print("\n=== Single File Upload ===")
    test_single_upload("test-file.xlsx", "data")
    
    print("\n=== Multiple File Upload ===")
    # test_multiple_upload(["file1.xlsx", "file2.csv"], "spreadsheets")
    
    print("\nTo test uploads, uncomment the test lines above and provide valid file paths.")
