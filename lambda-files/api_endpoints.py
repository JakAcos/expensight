#!/usr/bin/env python3
"""
REST API Endpoints for Travel Expense Audit Data
Flask-based API to serve audit results to front-end applications.
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.utils import secure_filename
import json
import os
import boto3
import uuid
from datetime import datetime
from botocore.exceptions import ClientError, NoCredentialsError
from dynamodb_integration import TravelAuditDynamoDB

app = Flask(__name__)
CORS(app)  # Enable CORS for front-end access

# Configuration
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'csv', 'xlsx'}

# AWS S3 Configuration
S3_BUCKET = os.environ.get('S3_BUCKET_NAME', 'dirty-data-traveler')
AWS_REGION = os.environ.get('AWS_REGION', 'us-west-2')

# Initialize S3 client
s3_client = boto3.client(
    's3',
    region_name=AWS_REGION,
    aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
    aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY')
)

# Initialize DynamoDB integration
db = TravelAuditDynamoDB()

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

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'service': 'Travel Expense Audit API'
    })

@app.route('/api/audit/summary', methods=['GET'])
def get_audit_summary():
    """Get audit summary for dashboard."""
    try:
        batch_id = request.args.get('batch_id')
        
        if batch_id:
            summary = db.get_audit_summary(batch_id=batch_id)
        else:
            # Get recent summaries
            summaries = db.get_audit_summary()
            summary = summaries[0] if summaries else {}
        
        return jsonify({
            'success': True,
            'data': summary
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/audit/anomalies', methods=['GET'])
def get_anomalies():
    """Get all anomalies requiring immediate attention."""
    try:
        limit = int(request.args.get('limit', 100))
        
        anomalies = db.get_anomalies(limit=limit)
        
        return jsonify({
            'success': True,
            'count': len(anomalies),
            'data': anomalies
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/audit/flagged', methods=['GET'])
def get_flagged_items():
    """Get items flagged for review."""
    try:
        category = request.args.get('category')
        limit = int(request.args.get('limit', 100))
        
        flagged = db.get_flagged_items(category=category, limit=limit)
        
        return jsonify({
            'success': True,
            'count': len(flagged),
            'data': flagged
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/employee/<employee_id>/audit-history', methods=['GET'])
def get_employee_audit_history(employee_id):
    """Get audit history for a specific employee."""
    try:
        limit = int(request.args.get('limit', 50))
        
        results = db.get_audit_results_by_employee(employee_id, limit=limit)
        
        return jsonify({
            'success': True,
            'employee_id': employee_id,
            'count': len(results),
            'data': results
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/employee/<employee_key>/offenses', methods=['GET'])
def get_employee_offenses(employee_key):
    """Get offense tracking for a specific employee."""
    try:
        offenses = db.get_offense_tracking(employee_key=employee_key)
        
        return jsonify({
            'success': True,
            'employee_key': employee_key,
            'data': offenses
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/offenses/all', methods=['GET'])
def get_all_offenses():
    """Get all employee offense tracking data."""
    try:
        offenses = db.get_offense_tracking()
        
        return jsonify({
            'success': True,
            'count': len(offenses),
            'data': offenses
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/audit/categories', methods=['GET'])
def get_category_breakdown():
    """Get expense breakdown by category."""
    try:
        # Get recent audit summary
        summaries = db.get_audit_summary()
        
        if summaries:
            categories = summaries[0].get('categories', {})
            
            # Format for front-end consumption
            formatted_categories = []
            for category, stats in categories.items():
                formatted_categories.append({
                    'category': category,
                    'total_expenses': stats['total'],
                    'anomalies': stats['anomalies'],
                    'flagged': stats['flagged'],
                    'total_amount': float(stats['total_amount']),
                    'average_amount': float(stats['total_amount']) / stats['total'] if stats['total'] > 0 else 0
                })
            
            return jsonify({
                'success': True,
                'data': formatted_categories
            })
        else:
            return jsonify({
                'success': True,
                'data': []
            })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/audit/violation-cards', methods=['GET'])
def get_violation_cards():
    """Get violation cards data for the dashboard."""
    try:
        # Get anomalies for violation data
        anomalies = db.get_anomalies(limit=100)
        
        # Calculate totals by category
        category_violations = {
            'HOTEL': {'amount': 0, 'count': 0},
            'AIRFARE': {'amount': 0, 'count': 0},
            'CAR RENTAL': {'amount': 0, 'count': 0},
            'MEALS': {'amount': 0, 'count': 0},
            'EXCEPTIONS': {'amount': 0, 'count': 0},
            'PAST DUE': {'amount': 0, 'count': 0}
        }
        
        # Aggregate violations by category
        for anomaly in anomalies:
            category = anomaly.get('category', 'EXCEPTIONS')
            amount = anomaly.get('amount', 0)
            
            if category in category_violations:
                category_violations[category]['amount'] += amount
                category_violations[category]['count'] += 1
        
        # Format for frontend
        violation_cards = [
            {
                'title': 'HOTEL VIOLATIONS',
                'amount': category_violations['HOTEL']['amount'],
                'count': category_violations['HOTEL']['count']
            },
            {
                'title': 'AIRFARE VIOLATIONS',
                'amount': category_violations['AIRFARE']['amount'],
                'count': category_violations['AIRFARE']['count']
            },
            {
                'title': 'CAR RENTAL VIOLATIONS',
                'amount': category_violations['CAR RENTAL']['amount'],
                'count': category_violations['CAR RENTAL']['count']
            },
            {
                'title': 'MEALS VIOLATIONS',
                'amount': category_violations['MEALS']['amount'],
                'count': category_violations['MEALS']['count']
            },
            {
                'title': 'EXCEPTIONS',
                'amount': category_violations['EXCEPTIONS']['amount'],
                'count': category_violations['EXCEPTIONS']['count']
            },
            {
                'title': 'PAST DUE',
                'amount': category_violations['PAST DUE']['amount'],
                'count': category_violations['PAST DUE']['count']
            }
        ]
        
        return jsonify({
            'success': True,
            'data': violation_cards
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/audit/dashboard', methods=['GET'])
def get_dashboard_data():
    """Get comprehensive dashboard data."""
    try:
        # Get summary data
        summaries = db.get_audit_summary()
        summary = summaries[0] if summaries else {}
        
        # Get recent anomalies
        recent_anomalies = db.get_anomalies(limit=50)
        
        # Get high-value flagged items
        flagged_items = db.get_flagged_items(limit=10)
        
        # Get offense summary
        all_offenses = db.get_offense_tracking()
        
        # Calculate additional metrics
        total_offenses = sum(offense.get('total_offenses', 0) for offense in all_offenses)
        
        # Calculate category breakdown for chart data
        category_totals = {
            'HOTEL': 0,
            'AIRFARE': 0,
            'CAR RENTAL': 0,
            'MEALS': 0,
            'EXCEPTIONS': 0,
            'PAST DUE': 0
        }
        
        # Aggregate amounts by category from anomalies
        for anomaly in recent_anomalies:
            category = anomaly.get('category', 'EXCEPTIONS')
            if category in category_totals:
                category_totals[category] += anomaly.get('amount', 0)
        
        # Convert to chart data format
        chart_data = [
            {'category': 'HOTEL', 'value': category_totals['HOTEL']},
            {'category': 'AIRFARE', 'value': category_totals['AIRFARE']},
            {'category': 'CAR RENTAL', 'value': category_totals['CAR RENTAL']},
            {'category': 'MEALS', 'value': category_totals['MEALS']},
            {'category': 'EXCEPTIONS', 'value': category_totals['EXCEPTIONS']},
            {'category': 'PAST DUE', 'value': category_totals['PAST DUE']}
        ]
        
        dashboard_data = {
            'summary': {
                'total_expenses': summary.get('total_expenses', 0),
                'total_anomalies': summary.get('total_anomalies', 0),
                'total_flagged': summary.get('total_flagged', 0),
                'employees_with_offenses': summary.get('employees_with_offenses', 0),
                'total_offenses': total_offenses,
                'processing_date': summary.get('processing_date', datetime.now().strftime('%Y-%m-%d'))
            },
            'recent_anomalies': recent_anomalies,
            'flagged_items': flagged_items,
            'categories': summary.get('categories', {}),
            'top_offenders': sorted(all_offenses, key=lambda x: x.get('total_offenses', 0), reverse=True)[:5],
            'chart_data': chart_data
        }
        
        return jsonify({
            'success': True,
            'data': dashboard_data
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/audit/search', methods=['GET'])
def search_audit_results():
    """Search audit results with filters."""
    try:
        # Get query parameters
        employee_id = request.args.get('employee_id')
        category = request.args.get('category')
        anomaly_only = request.args.get('anomaly_only', 'false').lower() == 'true'
        flagged_only = request.args.get('flagged_only', 'false').lower() == 'true'
        min_amount = request.args.get('min_amount', type=float)
        max_amount = request.args.get('max_amount', type=float)
        limit = int(request.args.get('limit', 100))
        
        # This is a simplified search - in production you'd use DynamoDB queries/scans with filters
        # For now, we'll get all results and filter in Python (not efficient for large datasets)
        
        if employee_id:
            results = db.get_audit_results_by_employee(employee_id, limit=limit)
        elif anomaly_only:
            results = db.get_anomalies(limit=limit)
        elif flagged_only:
            results = db.get_flagged_items(category=category, limit=limit)
        else:
            # Get recent results - you'd implement a more sophisticated search in production
            results = db.get_flagged_items(limit=limit)
        
        # Apply additional filters
        filtered_results = results
        
        if category:
            filtered_results = [r for r in filtered_results if r.get('category') == category]
        
        if min_amount is not None:
            filtered_results = [r for r in filtered_results if r.get('amount', 0) >= min_amount]
        
        if max_amount is not None:
            filtered_results = [r for r in filtered_results if r.get('amount', 0) <= max_amount]
        
        return jsonify({
            'success': True,
            'count': len(filtered_results),
            'data': filtered_results
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/upload', methods=['POST'])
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
        
        # Put files directly in root directory of S3 bucket
        s3_key = unique_filename
        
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
            'success': True,
            'message': 'File uploaded successfully',
            'data': {
                'filename': unique_filename,
                'original_filename': file.filename,
                's3_key': s3_key,
                'file_url': file_url,
                'bucket': S3_BUCKET
            }
        }), 200
        
    except NoCredentialsError:
        return jsonify({
            'success': False,
            'error': 'AWS credentials not found'
        }), 500
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'NoSuchBucket':
            return jsonify({
                'success': False,
                'error': f'S3 bucket "{S3_BUCKET}" does not exist'
            }), 500
        elif error_code == 'AccessDenied':
            return jsonify({
                'success': False,
                'error': 'Access denied to S3 bucket'
            }), 500
        else:
            return jsonify({
                'success': False,
                'error': f'AWS error: {str(e)}'
            }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Upload failed: {str(e)}'
        }), 500

@app.route('/api/upload/multiple', methods=['POST'])
def upload_multiple_files():
    """Upload multiple files to S3 bucket"""
    try:
        files = request.files.getlist('files')
        
        if not files or all(f.filename == '' for f in files):
            return jsonify({
                'success': False,
                'error': 'No files provided'
            }), 400
        
        uploaded_files = []
        errors = []
        
        # Put files directly in root directory of S3 bucket
        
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
                s3_key = unique_filename
                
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
            'success': True,
            'message': f'Processed {len(files)} files',
            'data': {
                'uploaded_files': uploaded_files,
                'errors': errors,
                'bucket': S3_BUCKET
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Multiple upload failed: {str(e)}'
        }), 500

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({
        'success': False,
        'error': 'Endpoint not found'
    }), 404

@app.errorhandler(413)
def too_large(e):
    """Handle file too large error"""
    return jsonify({
        'success': False,
        'error': 'File too large. Maximum size is 16MB'
    }), 413

@app.errorhandler(500)
def internal_error(error):
    return jsonify({
        'success': False,
        'error': 'Internal server error'
    }), 500

if __name__ == '__main__':
    print("Starting Travel Expense Audit API...")
    print("Available endpoints:")
    print("  GET /api/health - Health check")
    print("  GET /api/audit/summary - Audit summary")
    print("  GET /api/audit/anomalies - Get anomalies")
    print("  GET /api/audit/flagged - Get flagged items")
    print("  GET /api/audit/dashboard - Dashboard data")
    print("  GET /api/employee/<id>/audit-history - Employee audit history")
    print("  GET /api/employee/<key>/offenses - Employee offenses")
    print("  GET /api/offenses/all - All offenses")
    print("  GET /api/audit/categories - Category breakdown")
    print("  GET /api/audit/violation-cards - Violation cards data")
    print("  GET /api/audit/search - Search with filters")
    print("  POST /api/upload - Upload file to S3")
    print("  POST /api/upload/multiple - Upload multiple files to S3")
    print()
    
    # Validate S3 configuration
    if not S3_BUCKET or S3_BUCKET == 'excel-reports':
        print("Warning: Using default S3_BUCKET_NAME. Set S3_BUCKET_NAME environment variable for production.")
    
    app.run(debug=True, host='0.0.0.0', port=8080)
