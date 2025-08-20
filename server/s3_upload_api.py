import os
import boto3
from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
from botocore.exceptions import ClientError, NoCredentialsError
import uuid
from datetime import datetime

app = Flask(__name__)

# Configuration
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'csv', 'xlsx'}

# AWS S3 Configuration
S3_BUCKET = os.environ.get('S3_BUCKET_NAME', 'bucket-name')
AWS_REGION = os.environ.get('AWS_REGION', 'us-west-2')

# Initialize S3 client
s3_client = boto3.client(
    's3',
    region_name=AWS_REGION,
    aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
    aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY')
)

def allowed_file(filename):
    """Check if the file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def generate_unique_filename(filename):
    """Generate a unique filename to prevent conflicts"""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    unique_id = str(uuid.uuid4())[:8]
    name, ext = os.path.splitext(secure_filename(filename))
    return f"{name}_{timestamp}_{unique_id}{ext}"

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'service': 'S3 Upload API'}), 200

@app.route('/upload', methods=['POST'])
def upload_file():
    """Upload a file to S3 bucket"""
    try:
        # Check if file is present in request
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400

        file = request.files['file']

        # Check if file is selected
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        # Check if file type is allowed
        if not allowed_file(file.filename):
            return jsonify({
                'error': 'File type not allowed',
                'allowed_types': list(ALLOWED_EXTENSIONS)
            }), 400

        # Generate unique filename
        unique_filename = generate_unique_filename(file.filename)

        # Optional: Get custom folder path from request
        folder_path = request.form.get('folder', 'uploads')
        s3_key = f"{folder_path}/{unique_filename}"

        # Upload file to S3
        s3_client.upload_fileobj(
            file,
            S3_BUCKET,
            s3_key,
            ExtraArgs={
                'ContentType': file.content_type or 'application/octet-stream',
                'ServerSideEncryption': 'AES256'  # Enable server-side encryption
            }
        )

        # Generate the file URL
        file_url = f"https://{S3_BUCKET}.s3.{AWS_REGION}.amazonaws.com/{s3_key}"

        return jsonify({
            'message': 'File uploaded successfully',
            'filename': unique_filename,
            'original_filename': file.filename,
            's3_key': s3_key,
            'file_url': file_url,
            'bucket': S3_BUCKET
        }), 200

    except NoCredentialsError:
        return jsonify({'error': 'AWS credentials not found'}), 500
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'NoSuchBucket':
            return jsonify({'error': f'S3 bucket "{S3_BUCKET}" does not exist'}), 500
        elif error_code == 'AccessDenied':
            return jsonify({'error': 'Access denied to S3 bucket'}), 500
        else:
            return jsonify({'error': f'AWS error: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'error': f'Upload failed: {str(e)}'}), 500

@app.route('/upload/multiple', methods=['POST'])
def upload_multiple_files():
    """Upload multiple files to S3 bucket"""
    try:
        files = request.files.getlist('files')

        if not files or all(f.filename == '' for f in files):
            return jsonify({'error': 'No files provided'}), 400

        uploaded_files = []
        errors = []

        folder_path = request.form.get('folder', 'uploads')

        for file in files:
            if file.filename == '':
                continue

            if not allowed_file(file.filename):
                errors.append({
                    'filename': file.filename,
                    'error': 'File type not allowed'
                })
                continue

            try:
                unique_filename = generate_unique_filename(file.filename)
                s3_key = f"{folder_path}/{unique_filename}"

                s3_client.upload_fileobj(
                    file,
                    S3_BUCKET,
                    s3_key,
                    ExtraArgs={
                        'ContentType': file.content_type or 'application/octet-stream',
                        'ServerSideEncryption': 'AES256'
                    }
                )

                file_url = f"https://{S3_BUCKET}.s3.{AWS_REGION}.amazonaws.com/{s3_key}"

                uploaded_files.append({
                    'filename': unique_filename,
                    'original_filename': file.filename,
                    's3_key': s3_key,
                    'file_url': file_url
                })

            except Exception as e:
                errors.append({
                    'filename': file.filename,
                    'error': str(e)
                })

        return jsonify({
            'message': f'Processed {len(files)} files',
            'uploaded_files': uploaded_files,
            'errors': errors,
            'bucket': S3_BUCKET
        }), 200

    except Exception as e:
        return jsonify({'error': f'Multiple upload failed: {str(e)}'}), 500

@app.errorhandler(413)
def too_large(e):
    """Handle file too large error"""
    return jsonify({'error': 'File too large. Maximum size is 16MB'}), 413

if __name__ == '__main__':
    # Validate required environment variables
    if not S3_BUCKET or S3_BUCKET == 'your-bucket-name':
        print("Warning: S3_BUCKET_NAME environment variable not set")

    app.run(debug=True, host='0.0.0.0', port=8080)
