from flask import Flask, request, jsonify, render_template
import pandas as pd
import random
from collections import defaultdict
import io

app = Flask(__name__)

def allocate_groups(students):
    """
    Allocate students into groups with the following constraints:
    - 11 students per group (except last group which can have less)
    - Mixed departments (minimize same-department students)
    - Minimum 2 female and 5 male students per group
    """
    # Separate students by gender
    male_students = [s for s in students if str(s['gender']).lower() == 'male']
    female_students = [s for s in students if str(s['gender']).lower() == 'female']
    
    print(f"Total students: {len(students)}")
    print(f"Male students: {len(male_students)}")
    print(f"Female students: {len(female_students)}")
    
    # Check if we have enough students for the minimum requirements
    total_groups_possible = min(len(male_students) // 5, len(female_students) // 2)
    if total_groups_possible == 0:
        raise ValueError("Not enough students to form groups with minimum requirements (5 male, 2 female per group)")
    
    # Shuffle to ensure randomness
    random.shuffle(male_students)
    random.shuffle(female_students)
    
    # Calculate number of groups needed based on 11 students per group
    total_students = len(students)
    num_groups = total_students // 11
    if total_students % 11 > 0:
        num_groups += 1
    
    # Limit groups based on minimum requirements
    num_groups = min(num_groups, total_groups_possible)
    
    print(f"Creating {num_groups} groups")
    
    # Initialize groups
    groups = []
    for _ in range(num_groups):
        groups.append({
            'students': [],
            'male_count': 0,
            'female_count': 0,
            'department_count': defaultdict(int)
        })
    
    # First, allocate minimum female students to each group
    for group in groups:
        for _ in range(2):
            if female_students:
                student = female_students.pop()
                group['students'].append(student)
                group['female_count'] += 1
                group['department_count'][student['department']] += 1
    
    # Then, allocate minimum male students to each group
    for group in groups:
        for _ in range(5):
            if male_students:
                student = male_students.pop()
                group['students'].append(student)
                group['male_count'] += 1
                group['department_count'][student['department']] += 1
    
    # Combine remaining students
    remaining_students = male_students + female_students
    random.shuffle(remaining_students)
    
    # Allocate remaining students with department balancing
    # First fill all groups to exactly 11 students
    for group in groups:
        while len(group['students']) < 11 and remaining_students:
            # Find the best student to add (from least represented department)
            best_student = None
            min_department_count = float('inf')
            
            for i, student in enumerate(remaining_students):
                dept_count = group['department_count'][student['department']]
                if dept_count < min_department_count:
                    min_department_count = dept_count
                    best_student = student
                    best_index = i
            
            if best_student:
                # Add the best student to the group
                group['students'].append(best_student)
                if str(best_student['gender']).lower() == 'male':
                    group['male_count'] += 1
                else:
                    group['female_count'] += 1
                group['department_count'][best_student['department']] += 1
                # Remove from remaining students
                remaining_students.pop(best_index)
    
    # If there are still remaining students, add them to groups that have less than 11
    # This ensures the last group might have more than 11 if necessary
    for student in remaining_students:
        # Find group with fewest students
        best_group = None
        min_students = float('inf')
        
        for group in groups:
            if len(group['students']) < min_students:
                min_students = len(group['students'])
                best_group = group
        
        if best_group:
            best_group['students'].append(student)
            if str(student['gender']).lower() == 'male':
                best_group['male_count'] += 1
            else:
                best_group['female_count'] += 1
            best_group['department_count'][student['department']] += 1
    
    # Convert defaultdict to regular dict for JSON serialization
    for group in groups:
        group['department_count'] = dict(group['department_count'])
    
    # Print group statistics for debugging
    for i, group in enumerate(groups):
        print(f"Group {i+1}: {len(group['students'])} students, {group['male_count']} male, {group['female_count']} female, {len(group['department_count'])} departments")
    
    return groups

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/process', methods=['POST'])
def process_file():
    try:
        # Check if file was uploaded
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        
        # Check if file has a name
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Read the Excel file
        df = pd.read_excel(file)
        
        # Convert column names to lowercase for case-insensitive matching
        df.columns = [col.lower().strip() for col in df.columns]
        
        # Check required columns
        required_columns = ['student number', 'name', 'department', 'gender']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            return jsonify({'error': f'Missing required columns: {", ".join(missing_columns)}'}), 400
        
        # Convert to list of dictionaries and clean data
        students = []
        for _, row in df.iterrows():
            # Clean the data - handle NaN values and convert to string
            student_data = {
                'student_number': str(row['student number']) if pd.notna(row['student number']) else '',
                'name': str(row['name']) if pd.notna(row['name']) else '',
                'department': str(row['department']) if pd.notna(row['department']) else '',
                'gender': str(row['gender']) if pd.notna(row['gender']) else ''
            }
            
            # Skip empty rows
            if student_data['student_number'] or student_data['name']:
                students.append(student_data)
        
        if not students:
            return jsonify({'error': 'No valid student data found in the file'}), 400
        
        # Allocate students to groups
        groups = allocate_groups(students)
        
        return jsonify({'groups': groups})
    
    except Exception as e:
        import traceback
        print(f"Error: {str(e)}")
        print(traceback.format_exc())
        return jsonify({'error': f'Error processing file: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True)