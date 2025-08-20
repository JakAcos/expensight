#!/usr/bin/env python3
"""
Simple API to connect DynamoDB audit data to website
Provides endpoints to fetch anomalies, flagged items, and employee offense data.
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import boto3
import json
from decimal import Decimal
from boto3.dynamodb.conditions import Key, Attr

app = Flask(__name__)
CORS(app)  # Enable CORS for frontend access

# Initialize DynamoDB
dynamodb = boto3.resource('dynamodb', region_name='us-east-1')

# Table references
audit_results_table = dynamodb.Table('TravelAuditResults')
offense_tracking_table = dynamodb.Table('EmployeeOffenseTracking')
audit_summary_table = dynamodb.Table('AuditSummary')

class DecimalEncoder(json.JSONEncoder):
    """JSON encoder for DynamoDB Decimal types."""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)

app.json_encoder = DecimalEncoder

@app.route('/api/anomalies', methods=['GET'])
def get_anomalies():
    """Get all anomalies from DynamoDB."""
    try:
        # Get query parameters
        limit = int(request.args.get('limit', 100))
        category = request.args.get('category')
        employee_id = request.args.get('employee_id')
        
        # Build filter expression
        filter_expression = Attr('anomaly').eq(True)
        
        if category:
            filter_expression = filter_expression & Attr('category').eq(category)
        if employee_id:
            filter_expression = filter_expression & Attr('employeeID').eq(employee_id)
        
        # Query DynamoDB
        response = audit_results_table.scan(
            FilterExpression=filter_expression,
            Limit=limit
        )
        
        return jsonify({
            'success': True,
            'data': response['Items'],
            'count': len(response['Items'])
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/flagged', methods=['GET'])
def get_flagged():
    """Get all flagged items from DynamoDB."""
    try:
        # Get query parameters
        limit = int(request.args.get('limit', 100))
        category = request.args.get('category')
        employee_id = request.args.get('employee_id')
        
        # Build filter expression
        filter_expression = Attr('check_comment').eq(True) & Attr('anomaly').eq(False)
        
        if category:
            filter_expression = filter_expression & Attr('category').eq(category)
        if employee_id:
            filter_expression = filter_expression & Attr('employeeID').eq(employee_id)
        
        # Query DynamoDB
        response = audit_results_table.scan(
            FilterExpression=filter_expression,
            Limit=limit
        )
        
        return jsonify({
            'success': True,
            'data': response['Items'],
            'count': len(response['Items'])
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/offenses', methods=['GET'])
def get_offenses():
    """Get employee offense tracking data."""
    try:
        # Get all offense tracking data
        response = offense_tracking_table.scan()
        
        # Sort by total offenses (highest first)
        offenses = sorted(response['Items'], 
                         key=lambda x: x.get('total_offenses', 0), 
                         reverse=True)
        
        return jsonify({
            'success': True,
            'data': offenses,
            'count': len(offenses)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/employee/<employee_id>', methods=['GET'])
def get_employee_data(employee_id):
    """Get all audit data for a specific employee."""
    try:
        # Get employee's audit results
        response = audit_results_table.scan(
            FilterExpression=Attr('employeeID').eq(employee_id)
        )
        
        audit_data = response['Items']
        
        # Get employee's offense data
        offense_response = offense_tracking_table.scan(
            FilterExpression=Attr('employee_id').eq(employee_id)
        )
        
        offense_data = offense_response['Items']
        
        return jsonify({
            'success': True,
            'data': {
                'employee_id': employee_id,
                'audit_results': audit_data,
                'offenses': offense_data,
                'total_expenses': len(audit_data),
                'anomalies': len([item for item in audit_data if item.get('anomaly', False)]),
                'flagged': len([item for item in audit_data if item.get('check_comment', False)])
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/summary', methods=['GET'])
def get_summary():
    """Get audit summary data."""
    try:
        # Get latest audit summary
        response = audit_summary_table.scan(
            Limit=1
        )
        
        if response['Items']:
            summary = response['Items'][0]
            
            # Get real-time counts
            anomaly_response = audit_results_table.scan(
                FilterExpression=Attr('anomaly').eq(True),
                Select='COUNT'
            )
            
            flagged_response = audit_results_table.scan(
                FilterExpression=Attr('check_comment').eq(True),
                Select='COUNT'
            )
            
            summary['current_anomalies'] = anomaly_response['Count']
            summary['current_flagged'] = flagged_response['Count']
            
            return jsonify({
                'success': True,
                'data': summary
            })
        else:
            return jsonify({
                'success': False,
                'error': 'No summary data available'
            }), 404
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/search', methods=['GET'])
def search_expenses():
    """Search expenses with multiple filters."""
    try:
        # Get search parameters
        employee_id = request.args.get('employee_id')
        category = request.args.get('category')
        min_amount = request.args.get('min_amount', type=float)
        max_amount = request.args.get('max_amount', type=float)
        anomaly_only = request.args.get('anomaly_only', 'false').lower() == 'true'
        flagged_only = request.args.get('flagged_only', 'false').lower() == 'true'
        limit = int(request.args.get('limit', 100))
        
        # Build filter expressions
        filter_expressions = []
        
        if employee_id:
            filter_expressions.append(Attr('employeeID').eq(employee_id))
        if category:
            filter_expressions.append(Attr('category').eq(category))
        if min_amount is not None:
            filter_expressions.append(Attr('amount').gte(Decimal(str(min_amount))))
        if max_amount is not None:
            filter_expressions.append(Attr('amount').lte(Decimal(str(max_amount))))
        if anomaly_only:
            filter_expressions.append(Attr('anomaly').eq(True))
        if flagged_only:
            filter_expressions.append(Attr('check_comment').eq(True))
        
        # Combine filters
        if filter_expressions:
            filter_expression = filter_expressions[0]
            for expr in filter_expressions[1:]:
                filter_expression = filter_expression & expr
            
            response = audit_results_table.scan(
                FilterExpression=filter_expression,
                Limit=limit
            )
        else:
            response = audit_results_table.scan(Limit=limit)
        
        return jsonify({
            'success': True,
            'data': response['Items'],
            'count': response['Count']
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        'success': True,
        'status': 'healthy',
        'service': 'Travel Expense Audit API'
    })

if __name__ == '__main__':
    print("Starting Travel Expense Audit API...")
    print("Available endpoints:")
    print("  GET /api/anomalies - Get all anomalies")
    print("  GET /api/flagged - Get all flagged items")
    print("  GET /api/offenses - Get employee offense data")
    print("  GET /api/employee/<id> - Get specific employee data")
    print("  GET /api/summary - Get audit summary")
    print("  GET /api/search - Search with filters")
    print("  GET /api/health - Health check")
    print()
    print("Query parameters:")
    print("  ?limit=100 - Limit results")
    print("  ?category=HOTEL - Filter by category")
    print("  ?employee_id=123 - Filter by employee")
    print("  ?min_amount=100 - Minimum amount")
    print("  ?max_amount=1000 - Maximum amount")
    print("  ?anomaly_only=true - Only anomalies")
    print("  ?flagged_only=true - Only flagged items")
    print()
    
    app.run(debug=True, host='0.0.0.0', port=5000)
