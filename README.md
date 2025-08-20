# Expensight Travel Auditor
Providing insight on your travel expenses


## Project Overview
This project challenges participants to develop an AI-powered system to automate and enhance Cal Poly's travel audit process. The system will analyze travel expense data from Concur and other sources, using natural language processing and data analytics to identify patterns, policy violations, and areas of concern. The goal is to transform a manual, time-consuming quarterly audit process into an efficient, continuous monitoring system that provides actionable insights for management.

## Project Objectives
- Automate the analysis of travel and hospitality expense data
- Implement NLP to process expense report comments and documentation
- Create a continuous audit process instead of quarterly reviews
- Identify policy violations and exceptions automatically
- Track repeat policy violations across departments
- Generate actionable insights for management decision-making

## Manual Workflow
- Manual review of 7000+ rows of quarterly expense data
- Excel-based analysis using pivot tables
- Manual comparison against travel policies
- Human reading of comments and documentation
- Ad-hoc sampling for meal expenses
- Monthly manual data requests from Chancellor's Office
- Individual review of expense reports for additional context

## Key Pain Points
- Process takes 1.5 weeks per quarter to complete
- Excel crashes due to large data sets
- Inconsistent expense categorization
- Manual tracking of repeat offenders
- Delayed access to data through human intermediaries
- Limited ability to analyze trends across departments
- Time-consuming documentation review

## Ideal Solution Vision
- Automated continuous monitoring system
- Real-time data analysis and policy compliance checking
- NLP-powered review of expense documentation
- Interactive dashboards for management reporting
- Automated flagging of policy violations
- Trend analysis across departments and time periods
- Early warning system for potential issues

## Data Availability
- Concur travel expense data
- HR system data
- Travel policy documentation
- Historical expense reports and comments
- Policy exception records
- Department spending data
- Current audit procedures and guidelines

## Data Pipeline
- User uploads files
- goes into s3 bucket and gets cleaned and converted to json
- json gets inputted into dynamoDB
- analytics gets shown on website

## Tech Stack
- reactJS
- AWS S3, lambda, glue, Api Gateway, and dynamoDB




