#!/usr/bin/env python3
"""
DynamoDB Integration for Travel Expense Audit Results
Stores audit results and offense tracking in DynamoDB for front-end consumption.
"""

import boto3
import json
import uuid
from datetime import datetime
from decimal import Decimal
from boto3.dynamodb.conditions import Key, Attr

class TravelAuditDynamoDB:
    """DynamoDB integration for travel expense audit results."""
    
    def __init__(self, region='us-west-2'):
        """Initialize DynamoDB client and table references."""
        self.dynamodb = boto3.resource('dynamodb', region_name=region)
        
        # Table names - adjust these to match your DynamoDB tables
        self.audit_results_table = self.dynamodb.Table('TravelAuditResults')
        self.offense_tracking_table = self.dynamodb.Table('EmployeeOffenseTracking')
        self.audit_summary_table = self.dynamodb.Table('AuditSummary')
    
    def store_audit_results(self, audit_data, batch_id=None):
        """
        Store complete audit results in DynamoDB.
        
        Args:
            audit_data (dict): The audit results from Lambda function
            batch_id (str): Optional batch identifier for grouping results
        
        Returns:
            dict: Storage results with record counts
        """
        
        if not batch_id:
            batch_id = str(uuid.uuid4())
        
        timestamp = datetime.now().isoformat()
        
        # Parse the audit data
        if isinstance(audit_data, str):
            audit_data = json.loads(audit_data)
        
        if 'body' in audit_data:
            body_data = json.loads(audit_data['body'])
        else:
            body_data = audit_data
        
        # Check if this is raw expense data or processed audit results
        if 'expenses' in body_data:
            # Raw expense data - convert to audit results format
            raw_expenses = body_data.get('expenses', [])
            audit_results = self._convert_expenses_to_audit_results(raw_expenses)
            offense_summary = self._generate_offense_summary(audit_results)
        else:
            # Processed audit results
            audit_results = body_data.get('audit_results', [])
            offense_summary = body_data.get('offense_summary', {})
        
        # Store individual audit results
        audit_records_stored = self._store_individual_results(
            audit_results, batch_id, timestamp
        )
        
        # Store offense tracking data
        offense_records_stored = self._store_offense_tracking(
            offense_summary, batch_id, timestamp
        )
        
        # Store audit summary
        summary_stored = self._store_audit_summary(
            audit_results, offense_summary, batch_id, timestamp
        )
        
        return {
            'batch_id': batch_id,
            'timestamp': timestamp,
            'audit_records_stored': audit_records_stored,
            'offense_records_stored': offense_records_stored,
            'summary_stored': summary_stored
        }
    
    def _store_individual_results(self, audit_results, batch_id, timestamp):
        """Store individual expense audit results."""
        
        stored_count = 0
        
        # Use batch writing for efficiency
        with self.audit_results_table.batch_writer() as batch:
            for result in audit_results:
                # Convert floats to Decimal for DynamoDB
                item = self._convert_floats_to_decimal(result)
                
                # Add metadata
                item.update({
                    'audit_id': str(uuid.uuid4()),
                    'batch_id': batch_id,
                    'timestamp': timestamp,
                    'ttl': int((datetime.now().timestamp() + (365 * 24 * 60 * 60)))  # 1 year TTL
                })
                
                batch.put_item(Item=item)
                stored_count += 1
        
        return stored_count
    
    def _store_offense_tracking(self, offense_summary, batch_id, timestamp):
        """Store employee offense tracking data."""
        
        stored_count = 0
        
        with self.offense_tracking_table.batch_writer() as batch:
            for employee_key, offense_data in offense_summary.items():
                
                # Parse employee key (format: employeeIDdeptIDcollege)
                employee_info = self._parse_employee_key(employee_key)
                
                item = {
                    'employee_key': employee_key,
                    'employee_id': employee_info['employee_id'],
                    'dept_id': employee_info['dept_id'], 
                    'college': employee_info['college'],
                    'total_offenses': offense_data['total_offenses'],
                    'offenses': offense_data['offenses'],
                    'batch_id': batch_id,
                    'timestamp': timestamp,
                    'last_updated': timestamp,
                    'ttl': int((datetime.now().timestamp() + (365 * 24 * 60 * 60)))
                }
                
                batch.put_item(Item=item)
                stored_count += 1
        
        return stored_count
    
    def _store_audit_summary(self, audit_results, offense_summary, batch_id, timestamp):
        """Store high-level audit summary for dashboard."""
        
        # Calculate summary statistics
        total_expenses = len(audit_results)
        total_anomalies = sum(1 for r in audit_results if r.get('anomaly', False))
        total_flagged = sum(1 for r in audit_results if r.get('check_comment', False))
        
        # Category breakdown
        categories = {}
        for result in audit_results:
            category = result.get('category', 'UNKNOWN')
            if category not in categories:
                categories[category] = {
                    'total': 0,
                    'anomalies': 0,
                    'flagged': 0,
                    'total_amount': Decimal('0')
                }
            
            categories[category]['total'] += 1
            categories[category]['total_amount'] += Decimal(str(result.get('amount', 0)))
            
            if result.get('anomaly', False):
                categories[category]['anomalies'] += 1
            if result.get('check_comment', False):
                categories[category]['flagged'] += 1
        
        summary_item = {
            'batch_id': batch_id,
            'timestamp': timestamp,
            'total_expenses': total_expenses,
            'total_anomalies': total_anomalies,
            'total_flagged': total_flagged,
            'employees_with_offenses': len(offense_summary),
            'categories': categories,
            'processing_date': datetime.now().strftime('%Y-%m-%d'),
            'ttl': int((datetime.now().timestamp() + (365 * 24 * 60 * 60)))
        }
        
        self.audit_summary_table.put_item(Item=summary_item)
        return 1
    
    def get_audit_results_by_employee(self, employee_id, limit=50):
        """Retrieve audit results for a specific employee."""
        
        response = self.audit_results_table.scan(
            FilterExpression=Attr('employeeID').eq(employee_id),
            Limit=limit
        )
        
        return self._convert_decimal_to_float(response['Items'])
    
    def get_offense_tracking(self, employee_key=None):
        """Retrieve offense tracking data."""
        
        if employee_key:
            response = self.offense_tracking_table.get_item(
                Key={'employee_key': employee_key}
            )
            return self._convert_decimal_to_float(response.get('Item', {}))
        else:
            response = self.offense_tracking_table.scan()
            return self._convert_decimal_to_float(response['Items'])
    
    def get_audit_summary(self, batch_id=None, date_range=None):
        """Retrieve audit summary data for dashboard."""
        
        if batch_id:
            response = self.audit_summary_table.get_item(
                Key={'batch_id': batch_id}
            )
            return self._convert_decimal_to_float(response.get('Item', {}))
        else:
            # Get recent summaries
            response = self.audit_summary_table.scan(
                Limit=10
            )
            return self._convert_decimal_to_float(response['Items'])
    
    def get_flagged_items(self, category=None, limit=100):
        """Retrieve items flagged for review."""
        
        if category:
            response = self.audit_results_table.scan(
                FilterExpression=Attr('category').eq(category) & Attr('check_comment').eq(True),
                Limit=limit
            )
        else:
            response = self.audit_results_table.scan(
                FilterExpression=Attr('check_comment').eq(True),
                Limit=limit
            )
        
        return self._convert_decimal_to_float(response['Items'])
    
    def get_anomalies(self, limit=100):
        """Retrieve all anomalies requiring immediate attention."""
        
        response = self.audit_results_table.scan(
            FilterExpression=Attr('anomaly').eq(True),
            Limit=limit
        )
        
        return self._convert_decimal_to_float(response['Items'])
    
    def _parse_employee_key(self, employee_key):
        """Parse employee key to extract individual components."""
        # This is a simplified parser - you might need to adjust based on your data
        # Format: employeeIDdeptIDcollege
        
        # For the test data format like "405437Level 1San Luis Obispo"
        # This is a heuristic approach - in production you'd want more robust parsing
        
        parts = employee_key.split()
        if len(parts) >= 3:
            employee_id = parts[0][:6] if len(parts[0]) > 6 else parts[0]  # Assume first 6 chars are employee ID
            dept_id = ' '.join(parts[:-2]) if len(parts) > 3 else parts[1] if len(parts) > 1 else ''
            college = ' '.join(parts[-2:]) if len(parts) >= 2 else ''
        else:
            # Fallback parsing
            employee_id = employee_key[:6] if len(employee_key) > 6 else employee_key
            dept_id = employee_key[6:] if len(employee_key) > 6 else ''
            college = ''
        
        return {
            'employee_id': employee_id,
            'dept_id': dept_id,
            'college': college
        }
    
    def _convert_floats_to_decimal(self, obj):
        """Convert float values to Decimal for DynamoDB storage."""
        if isinstance(obj, dict):
            return {k: self._convert_floats_to_decimal(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._convert_floats_to_decimal(item) for item in obj]
        elif isinstance(obj, float):
            return Decimal(str(obj))
        elif isinstance(obj, int):
            return obj  # Keep integers as integers
        elif obj is None:
            return None
        else:
            return obj
    
    def _convert_decimal_to_float(self, obj):
        """Convert Decimal values back to float for JSON serialization."""
        if isinstance(obj, dict):
            return {k: self._convert_decimal_to_float(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._convert_decimal_to_float(item) for item in obj]
        elif isinstance(obj, Decimal):
            return float(obj)
        else:
            return obj
    
    def _convert_expenses_to_audit_results(self, raw_expenses):
        """Convert raw expense data to audit results format."""
        audit_results = []
        
        for expense in raw_expenses:
            # Convert expense to Decimal format first
            expense_decimal = self._convert_floats_to_decimal(expense)
            
            # Create audit result with basic flags
            audit_result = expense_decimal.copy()
            
            # Add audit-specific fields
            audit_result['anomaly'] = self._detect_anomaly(expense_decimal)
            audit_result['check_comment'] = bool(expense_decimal.get('comment', '').strip())
            
            audit_results.append(audit_result)
        
        return audit_results
    
    def _detect_anomaly(self, expense):
        """Detect if an expense has anomalies."""
        # Simple anomaly detection logic
        amount = expense.get('amount', 0)
        approved_amount = expense.get('approvedAmount', 0)
        comment = expense.get('comment', '')
        
        # Convert to float for comparison if needed
        if isinstance(amount, Decimal):
            amount = float(amount)
        if isinstance(approved_amount, Decimal):
            approved_amount = float(approved_amount)
        
        # Flag as anomaly if:
        # 1. Amount exceeds approved amount significantly
        # 2. Amount is very high for the category
        # 3. Comment indicates issues
        
        if approved_amount > 0 and amount > approved_amount * 1.2:  # 20% over approved
            return True
        
        if amount > 1000 and expense.get('category') in ['MEALS', 'CAR_RENTAL']:
            return True
        
        if any(word in comment.lower() for word in ['exceeded', 'no justification', 'only option']):
            return True
        
        return False
    

    
    def _generate_offense_summary(self, audit_results):
        """Generate offense summary from audit results."""
        offense_summary = {}
        
        for result in audit_results:
            if result.get('anomaly', False) or result.get('check_comment', False):
                employee_id = result.get('employeeID', '')
                dept_id = result.get('deptID', '')
                college = result.get('college', '')
                
                # Create employee key
                employee_key = f"{employee_id} {dept_id} {college}".strip()
                
                if employee_key not in offense_summary:
                    offense_summary[employee_key] = {
                        'total_offenses': 0,
                        'offenses': []
                    }
                
                offense_summary[employee_key]['total_offenses'] += 1
                offense_summary[employee_key]['offenses'].append({
                    'category': result.get('category', ''),
                    'amount': result.get('amount', 0),
                    'comment': result.get('comment', ''),
                    'date': result.get('submissionDate', '')
                })
        
        return offense_summary

def create_dynamodb_tables(region='us-west-2'):
    """Create the required DynamoDB tables."""
    
    dynamodb = boto3.resource('dynamodb', region_name=region)
    
    # Table definitions
    tables = [
        {
            'TableName': 'TravelAuditResults',
            'KeySchema': [
                {'AttributeName': 'audit_id', 'KeyType': 'HASH'}
            ],
            'AttributeDefinitions': [
                {'AttributeName': 'audit_id', 'AttributeType': 'S'},
                {'AttributeName': 'employeeID', 'AttributeType': 'S'},
                {'AttributeName': 'batch_id', 'AttributeType': 'S'}
            ],
            'GlobalSecondaryIndexes': [
                {
                    'IndexName': 'EmployeeIndex',
                    'KeySchema': [
                        {'AttributeName': 'employeeID', 'KeyType': 'HASH'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'}
                },
                {
                    'IndexName': 'BatchIndex',
                    'KeySchema': [
                        {'AttributeName': 'batch_id', 'KeyType': 'HASH'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'}
                }
            ],
            'BillingMode': 'PAY_PER_REQUEST'
        },
        {
            'TableName': 'EmployeeOffenseTracking',
            'KeySchema': [
                {'AttributeName': 'employee_key', 'KeyType': 'HASH'}
            ],
            'AttributeDefinitions': [
                {'AttributeName': 'employee_key', 'AttributeType': 'S'}
            ],
            'BillingMode': 'PAY_PER_REQUEST'
        },
        {
            'TableName': 'AuditSummary',
            'KeySchema': [
                {'AttributeName': 'batch_id', 'KeyType': 'HASH'}
            ],
            'AttributeDefinitions': [
                {'AttributeName': 'batch_id', 'AttributeType': 'S'}
            ],
            'BillingMode': 'PAY_PER_REQUEST'
        }
    ]
    
    created_tables = []
    
    for table_def in tables:
        try:
            table = dynamodb.create_table(**table_def)
            # Wait for table to be created
            table.meta.client.get_waiter('table_exists').wait(TableName=table_def['TableName'])
            created_tables.append(table_def['TableName'])
            print(f"Created table: {table_def['TableName']}")
        except Exception as e:
            print(f"Error creating table {table_def['TableName']}: {e}")
    
    return created_tables

# Example usage and testing
if __name__ == "__main__":
    # Example of how to use the DynamoDB integration
    
    print("Travel Expense Audit - DynamoDB Integration")
    print("=" * 50)
    
    # Load sample audit results
    try:
        with open('test-expenses_converted.json', 'r') as f:
            sample_results = json.load(f)
        
        # Create tables first
        print("Creating DynamoDB tables...")
        create_dynamodb_tables()
        
        # Initialize DynamoDB integration
        db_integration = TravelAuditDynamoDB()
        
        # Store the results
        print("Storing audit results in DynamoDB...")
        storage_result = db_integration.store_audit_results(sample_results)
        
        print(f"Storage completed:")
        print(f"  Batch ID: {storage_result['batch_id']}")
        print(f"  Audit records: {storage_result['audit_records_stored']}")
        print(f"  Offense records: {storage_result['offense_records_stored']}")
        print(f"  Summary records: {storage_result['summary_stored']}")
        
        # Example queries
        print("\nExample queries:")
        
        # Get anomalies
        anomalies = db_integration.get_anomalies(limit=5)
        print(f"Found {len(anomalies)} anomalies")
        
        # Get flagged items
        flagged = db_integration.get_flagged_items(limit=5)
        print(f"Found {len(flagged)} flagged items")
        
        # Get offense tracking
        offenses = db_integration.get_offense_tracking()
        print(f"Found {len(offenses)} employees with offenses")
        
    except FileNotFoundError:
        print("Sample audit results file not found. Run the audit first.")
    except Exception as e:
        print(f"Error: {e}")
        print("\nTo create DynamoDB tables, run:")
        print("python3 dynamodb_integration.py --create-tables")
