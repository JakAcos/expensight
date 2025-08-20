#!/usr/bin/env python3
"""
CSV to JSON Converter for Travel Expense Data
Converts CSV expense data to JSON format for DynamoDB integration.
"""

import csv
import json
import sys
from datetime import datetime

def csv_to_json(csv_file_path, json_file_path=None):
    """
    Convert CSV expense data to JSON format.
    
    Args:
        csv_file_path (str): Path to the CSV file
        json_file_path (str): Optional path for output JSON file
    
    Returns:
        dict: The converted JSON data
    """
    
    expenses = []
    
    try:
        with open(csv_file_path, 'r', encoding='utf-8') as csvfile:
            # Read CSV with DictReader to use column headers
            reader = csv.DictReader(csvfile)
            
            for row in reader:
                # Convert the row to the expected format
                expense = {
                    'employeeID': row.get('Employee ID', ''),
                    'deptID': row.get('Employee DeptID Tree Lvl 1', ''),
                    'college': row.get('Campus', ''),
                    'category': _map_expense_type(row.get('Expense Type', '')),
                    'amount': float(row.get('Expense Amount (rpt)', 0)),
                    'comment': row.get('Entry Comment(s)', ''),
                    'travelStartDate': row.get('Travel Start Date', ''),
                    'travelEndDate': row.get('Travel End Date', ''),
                    'submissionDate': row.get('First Submitted Date', ''),
                    'employeeName': row.get('Employee Name', ''),
                    'tripName': row.get('Report/Trip Name', ''),
                    'vendor': row.get('Vendor', ''),
                    'approvedAmount': float(row.get('Approved Amount (rpt)', 0)),
                    'reportKey': row.get('Report Key', ''),
                    'tripType': row.get('Trip Type', ''),
                    'vendorCity': row.get('Vendor City/Location', ''),
                    'vendorState': row.get('Vendor State/Province/Region', ''),
                    'transportationType': row.get('Transportation Type', ''),
                    'isPersonalExpense': row.get('Is Personal Expense?', 'No') == 'Yes',
                    'paymentType': row.get('Payment Type', ''),
                    'tripPurpose': row.get('Trip Purpose', ''),
                    'division': row.get('Division', ''),
                    'department': row.get('Department', ''),
                    'position': row.get('Position Ldescr', ''),
                    'totalApprovedAmount': float(row.get('Total Approved Amount (rpt)', 0)),
                    'processorApprovalDate': row.get('Processor Approval Date', ''),
                    'sentForPaymentDate': row.get('Sent for Payment Date', ''),
                    'paidDate': row.get('Paid Date', ''),
                    'authorizedDate': row.get('Authorized Date', ''),
                    'city': row.get('City', ''),
                    'country': row.get('Country', '')
                }
                
                # Add meal-specific fields if it's a meal expense
                if expense['category'] == 'MEALS':
                    expense['isGroupMeal'] = False  # Default value
                    expense['isAthleticsRelated'] = False  # Default value
                    expense['mealType'] = ''  # Default value
                
                expenses.append(expense)
        
        # Create the final JSON structure
        json_data = {
            'expenses': expenses,
            'metadata': {
                'conversion_date': datetime.now().isoformat(),
                'source_file': csv_file_path,
                'total_expenses': len(expenses),
                'categories': _get_category_breakdown(expenses)
            }
        }
        
        # Save to JSON file if path provided
        if json_file_path:
            with open(json_file_path, 'w', encoding='utf-8') as jsonfile:
                json.dump(json_data, jsonfile, indent=2, ensure_ascii=False)
            print(f"Converted {len(expenses)} expenses to {json_file_path}")
        
        return json_data
        
    except FileNotFoundError:
        print(f"Error: CSV file '{csv_file_path}' not found.")
        return None
    except Exception as e:
        print(f"Error converting CSV: {e}")
        return None

def _map_expense_type(expense_type):
    """
    Map CSV expense types to standardized categories.
    
    Args:
        expense_type (str): The expense type from CSV
    
    Returns:
        str: Standardized category
    """
    expense_type = expense_type.upper().strip()
    
    # Map common expense types to standardized categories
    mappings = {
        'HOTEL/LODGING': 'HOTEL',
        'AIRFARE': 'AIRFARE',
        'MEALS': 'MEALS',
        'TRANSPORTATION': 'CAR_RENTAL',
        'CAR RENTAL': 'CAR_RENTAL',
        'MILEAGE': 'MILEAGE',
        'PARKING': 'PARKING',
        'TAXI': 'TRANSPORTATION',
        'UBER': 'TRANSPORTATION',
        'LYFT': 'TRANSPORTATION',
        'TRAIN': 'TRANSPORTATION',
        'BUS': 'TRANSPORTATION',
        'RENTAL CAR': 'CAR_RENTAL',
        'CAR RENTAL': 'CAR_RENTAL'
    }
    
    return mappings.get(expense_type, expense_type)

def _get_category_breakdown(expenses):
    """
    Get breakdown of expenses by category.
    
    Args:
        expenses (list): List of expense dictionaries
    
    Returns:
        dict: Category breakdown
    """
    categories = {}
    
    for expense in expenses:
        category = expense.get('category', 'UNKNOWN')
        if category not in categories:
            categories[category] = {
                'count': 0,
                'total_amount': 0
            }
        
        categories[category]['count'] += 1
        categories[category]['total_amount'] += expense.get('amount', 0)
    
    return categories

def main():
    """Main function for command line usage."""
    if len(sys.argv) < 2:
        print("Usage: python3 csv_to_json_converter.py <csv_file> [json_output_file]")
        print("Example: python3 csv_to_json_converter.py test-expenses.csv test-expenses_converted.json")
        sys.exit(1)
    
    csv_file = sys.argv[1]
    json_file = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not json_file:
        # Generate default output filename
        base_name = csv_file.rsplit('.', 1)[0]
        json_file = f"{base_name}_converted.json"
    
    print(f"Converting {csv_file} to {json_file}...")
    
    result = csv_to_json(csv_file, json_file)
    
    if result:
        print(f"Successfully converted {len(result['expenses'])} expenses")
        print(f"Categories found: {list(result['metadata']['categories'].keys())}")
    else:
        print("Conversion failed")
        sys.exit(1)

if __name__ == "__main__":
    main()
