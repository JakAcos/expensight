import json
import boto3
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple

def lambda_handler(event, context):
    """
    AWS Lambda function to audit travel expenses based on company policies.
    
    Expected event structure:
    {
        "expenses": [
            {
                "employeeID": "123",
                "deptID": "2", 
                "college": "Engineering",
                "category": "HOTEL|AIRFARE|CAR_RENTAL|MEALS|ATHLETICS",
                "amount": 450.00,
                "comment": "Hotel stay description",
                "travelStartDate": "2025-07-15",
                "travelEndDate": "2025-07-20",
                "submissionDate": "2025-07-25",
                "mealType": "breakfast|lunch|dinner", # for meals only
                "isGroupMeal": true, # for meals only
                "isAthleticsRelated": false # for group meals only
            }
        ]
    }
    """
    
    try:
        expenses = event.get('expenses', [])
        audit_results = []
        offense_tracker = {}
        
        for expense in expenses:
            result = audit_expense(expense, offense_tracker)
            audit_results.append(result)
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'audit_results': audit_results,
                'offense_summary': offense_tracker
            })
        }
        
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e)
            })
        }

def audit_expense(expense: Dict[str, Any], offense_tracker: Dict[str, Dict]) -> Dict[str, Any]:
    """Audit a single expense based on company policies."""
    
    result = {
        'employeeID': expense.get('employeeID'),
        'category': expense.get('category'),
        'amount': expense.get('amount'),
        'flags': [],
        'tags': [],
        'anomaly': False,
        'check_comment': False,
        'acceptable': True
    }
    
    category = expense.get('category', '').upper()
    amount = float(expense.get('amount', 0))
    comment = expense.get('comment', '')
    
    # Check for overdue submission first (applies to all categories)
    check_overdue_submission(expense, result, offense_tracker)
    
    # Category-specific auditing
    if category == 'HOTEL':
        audit_hotel(amount, result)
    elif category == 'AIRFARE':
        audit_airfare(amount, result)
    elif category == 'CAR_RENTAL':
        audit_car_rental(expense, result)
    elif category == 'MEALS':
        audit_meals(expense, result, offense_tracker)
    elif category == 'ATHLETICS':
        audit_athletics(amount, result)
    
    # Check if comment justifies purchase when CHECK_COM is flagged
    if result['check_comment'] and not comment.strip():
        result['anomaly'] = True
        result['flags'].append('Missing required comment justification')
        track_offense(expense, offense_tracker, 'Missing Comment Justification')
    
    return result

def audit_hotel(amount: float, result: Dict[str, Any]) -> None:
    """Audit hotel expenses."""
    if amount > 500:
        result['check_comment'] = True
        result['flags'].append('Hotel amount > $500 - requires comment review')
    elif amount >= 333:  # Assuming ? means >= based on context
        result['check_comment'] = True
        result['flags'].append('Hotel amount >= $333 - requires comment review')
    # else amount is acceptable (no action needed)

def audit_airfare(amount: float, result: Dict[str, Any]) -> None:
    """Audit airfare expenses."""
    if amount > 1500:
        result['check_comment'] = True
        result['flags'].append('Airfare amount > $1500 - requires comment review')
    # else amount is acceptable (no action needed)

def audit_car_rental(expense: Dict[str, Any], result: Dict[str, Any]) -> None:
    """Audit car rental expenses."""
    amount = float(expense.get('amount', 0))
    start_date = expense.get('travelStartDate')
    end_date = expense.get('travelEndDate')
    
    if start_date and end_date:
        try:
            s_date = datetime.strptime(start_date, '%Y-%m-%d')
            e_date = datetime.strptime(end_date, '%Y-%m-%d')
            duration = (e_date - s_date).days
            
            if duration > 0:
                daily_rate = amount / duration
                result['flags'].append(f'Car rental daily rate: ${daily_rate:.2f}')
                
                if daily_rate > 36.04:
                    result['check_comment'] = True
                    result['flags'].append('Car rental daily rate > $36.04 - requires comment review')
            else:
                result['flags'].append('Invalid travel dates for car rental')
                
        except ValueError:
            result['flags'].append('Invalid date format for car rental audit')
    else:
        result['flags'].append('Missing travel dates for car rental audit')

def audit_meals(expense: Dict[str, Any], result: Dict[str, Any], offense_tracker: Dict[str, Dict]) -> None:
    """Audit meal expenses."""
    amount = float(expense.get('amount', 0))
    is_group_meal = expense.get('isGroupMeal', False)
    is_athletics_related = expense.get('isAthleticsRelated', False)
    meal_type = expense.get('mealType', '').lower()
    
    if not is_group_meal:
        # Individual meal
        if amount > 55:
            result['check_comment'] = True
            result['flags'].append('Individual meal > $55 - requires comment review')
    else:
        # Group meal
        if is_athletics_related:
            result['tags'].append('athletics')
            
        result['check_comment'] = True
        result['flags'].append('Group meal - requires meal type verification')
        
        # Check if meal type is specified
        if not meal_type or meal_type not in ['breakfast', 'lunch', 'dinner']:
            result['anomaly'] = True
            result['flags'].append('Group meal missing meal type description')
            track_offense(expense, offense_tracker, 'Missing Meal Type Description')
        else:
            # Check meal type limits
            meal_limits = {'breakfast': 30, 'lunch': 60, 'dinner': 90}
            limit = meal_limits.get(meal_type, 0)
            
            if amount > limit:
                result['check_comment'] = True
                result['flags'].append(f'{meal_type.title()} amount > ${limit} - requires reasonableness assessment')

def audit_athletics(amount: float, result: Dict[str, Any]) -> None:
    """Audit athletics expenses."""
    if amount > 30:
        result['check_comment'] = True
        result['flags'].append('Athletics amount > $30 - requires comment review')
    # else amount is acceptable (no action needed)

def check_overdue_submission(expense: Dict[str, Any], result: Dict[str, Any], offense_tracker: Dict[str, Dict]) -> None:
    """Check if submission is overdue (>30 days after travel end date)."""
    end_date = expense.get('travelEndDate')
    submission_date = expense.get('submissionDate')
    
    if end_date and submission_date:
        try:
            e_date = datetime.strptime(end_date, '%Y-%m-%d')
            sub_date = datetime.strptime(submission_date, '%Y-%m-%d')
            
            days_diff = (sub_date - e_date).days
            
            if days_diff > 30:
                result['tags'].append('OVERDUE')
                result['anomaly'] = True
                result['flags'].append(f'Overdue submission: {days_diff} days after travel end')
                track_offense(expense, offense_tracker, 'Overdue Submission')
                
        except ValueError:
            result['flags'].append('Invalid date format for overdue check')

def track_offense(expense: Dict[str, Any], offense_tracker: Dict[str, Dict], offense_type: str) -> None:
    """Track offenses by employee/department/college key."""
    employee_id = expense.get('employeeID', '')
    dept_id = expense.get('deptID', '')
    college = expense.get('college', '')
    submission_date = expense.get('submissionDate', datetime.now().strftime('%Y-%m-%d'))
    
    # Create key as specified: [employeeID][deptID][college]
    key = f"{employee_id}{dept_id}{college}"
    
    if key not in offense_tracker:
        offense_tracker[key] = {
            'total_offenses': 0,
            'offenses': []
        }
    
    offense_tracker[key]['total_offenses'] += 1
    offense_tracker[key]['offenses'].append({
        'date': submission_date,
        'issue': offense_type,
        'offense_number': offense_tracker[key]['total_offenses']
    })

# Example usage and testing
if __name__ == "__main__":
    # Test data
    test_event = {
        "expenses": [
            {
                "employeeID": "123",
                "deptID": "2",
                "college": "Engineering",
                "category": "HOTEL",
                "amount": 600.00,
                "comment": "Extended stay for conference",
                "travelStartDate": "2025-07-15",
                "travelEndDate": "2025-07-20",
                "submissionDate": "2025-07-25"
            },
            {
                "employeeID": "456",
                "deptID": "3",
                "college": "Business",
                "category": "MEALS",
                "amount": 75.00,
                "comment": "",
                "travelStartDate": "2025-07-10",
                "travelEndDate": "2025-07-12",
                "submissionDate": "2025-08-15",
                "isGroupMeal": True,
                "isAthleticsRelated": True,
                "mealType": ""
            }
        ]
    }
    
    # Test the function
    result = lambda_handler(test_event, None)
    print(json.dumps(result, indent=2))
