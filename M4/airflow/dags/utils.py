import pandas as pd
# for visualisation
import numpy as np
#import matplotlib.pyplot as plt
#import seaborn as sns
#import warnings
from scipy import stats
from sklearn.preprocessing import StandardScaler
from sklearn.preprocessing import MinMaxScaler
import requests
from bs4 import BeautifulSoup
lookup_dict = {'column': [], 'original': [], 'imputed': [],'imputing_method':[], 'ids_needed': [], 'ids': []}
lookup_dict_extra = {'column': [], 'original': [], 'imputed': [],'imputing_method':[], 'ids_needed': [], 'ids': []}

def update_lookup(column, original, imputed,reason):
    lookup_dict['column'].append(column)
    lookup_dict['original'].append(original)
    lookup_dict['imputed'].append(imputed)
    lookup_dict['imputing_method'].append(reason)
    lookup_dict['ids_needed'].append(0)  # Default value
    lookup_dict['ids'].append(np.nan)    # Default value

def update_lookup_advanced(column, original, imputed, reason,ids_needed, ids):
    lookup_dict['column'].append(column)
    lookup_dict['original'].append(original)
    lookup_dict['imputing_method'].append(reason)    
    lookup_dict['imputed'].append(imputed)
    lookup_dict['ids_needed'].append(ids_needed)
    lookup_dict['ids'].append(ids)
#just clean the data a bit before asking the questions for data explration
#2.2.1
def clean_dataframe(df):
    #Tidy up the column names, make sure there are no spaces
    df.columns = df.columns.str.lower()
    df.columns = df.columns.str.replace(' ', '_')
# Choose a suitable column index
    are_unique = df['loan_id'].is_unique
    
    if(are_unique):
        df.set_index('loan_id', inplace=True)
        df = df.drop(columns=['customer_id'])
    else:
        df.set_index('customer_id', inplace=True)
        

#Observe, comment on, and handle inconsistent data. 
    df = df.drop_duplicates()
    df = df.drop(columns=['description'])
    are_identical = df['addr_state'].equals(df['state'])
    if are_identical:
        df = df.drop(columns=['state'])
   # Example of cleaning: applying the lowercase transformation to each column that contains strings
    for column in df.columns:
        if df[column].dtype == 'object':  # Check if the column contains strings (object type)
            df[column] = df[column].map(lambda x: x.lower() if isinstance(x, str) else x)
   
    
    #df = df.map(lambda x: x.lower() if isinstance(x, str) else x)
    df['type'] = df['type'].replace('joint app', 'joint')
    update_lookup('type', 'joint app', 'joint','data concstincy (joint app and goint have the same meaning)')
    df['zip_code'] = df['zip_code'].str.replace('xx$', '', regex=True)
    update_lookup('zip_code', 'xx', '','xx do not mean nothing')
   

    unique_emp_length_before = df['emp_length'].unique()
# Step 1: Replace '10+ years' with '11' and '< 1 year' with '0.5'
    df['emp_length'] = df['emp_length'].replace({'10+ years': '11', '< 1 year': '0.5'})
# Step 2: Remove 'years' and 'year'
    df['emp_length'] = df['emp_length'].str.replace(' years', '', regex=False).str.replace(' year', '', regex=False)
# Step 3: Convert to numeric
    df['emp_length'] = pd.to_numeric(df['emp_length'])
    unique_emp_length_after = df['emp_length'].unique()
    # Automatically create entries for the lookup table
    for i in range(len(unique_emp_length_before)):
            original_value = unique_emp_length_before[i]
            new_value = unique_emp_length_after[i] if i < len(unique_emp_length_after) else 'Unchanged'
    # Add to lookup table
            update_lookup('emp_length', original_value, new_value,'data consistency convert all values to numbers')

    
    df['term'].replace(' 36 months',36,inplace=True)
    update_lookup('term', ' 36 months', 36,'convert all values to numbers')
    df['term'].replace(' 60 months',60,inplace=True)
    update_lookup('term', ' 60 months', 60,'convert all values to numbers')
    are_identical = df['loan_amount'].equals(df['funded_amount'])
    return df

def missing_values(df):
    #MNAR:
 
   
    df['annual_inc_joint'] = df['annual_inc_joint'].fillna(0)
    update_lookup('annual_inc_joint', np.nan, 0,'remove nans')  # or whatever you want to track

    
    #MAR:
    missing_int_rate_ids = df[df['int_rate'].isnull()].groupby('grade').apply(lambda x: x.index.tolist())
    mean_int_rate_by_grade = df.groupby('grade')['int_rate'].mean()
    # Step 2: Fill missing int_rate values based on the mean for each grade
    df['int_rate'] = df['int_rate'].fillna(df['grade'].map(mean_int_rate_by_grade))
    for grade, ids in missing_int_rate_ids.items():
        # Get the mean int_rate for the current grade
        mean_rate = mean_int_rate_by_grade[grade]
        # Update the lookup table
        update_lookup_advanced('int_rate', np.nan, mean_rate,'mean by grade', 1, ids)   
    # Step 1: Calculate the mean annual income by job title
    # Step 1: Get counts of each job title
    job_title_counts = df['emp_title'].value_counts()
    # Step 2: Filter for job titles that occur more than 5 times
    top_job_titles = job_title_counts[job_title_counts > 5].index
    # Step 3: Calculate the mean income for these job titles
    mean_income_by_job = df[df['emp_title'].isin(top_job_titles)].groupby('emp_title')['annual_inc'].mean()
    # Step 2: Fill missing emp_title based on nearest mean annual income
    # Function to find the nearest mean
    def find_nearest_emp_title(missing_income, mean_income_series):
        # Calculate absolute differences
        differences = mean_income_series - missing_income
        absolute_differences = differences.abs()
        # Get the index of the smallest difference
        closest_index = absolute_differences.argsort()[:1]
    # Retrieve the corresponding emp_title
        return mean_income_series.iloc[closest_index].index[0]
    # Step 3: Iterate over rows with missing emp_title
    missing_emp_titles = df[df['emp_title'].isnull()]
    imputed_titles_group = {}
    for index, row in missing_emp_titles.iterrows():
        missing_income = row['annual_inc']
        if pd.notnull(missing_income):
            # Ensure we have a valid annual income
            nearest_emp_title = find_nearest_emp_title(missing_income, mean_income_by_job)
            if nearest_emp_title not in imputed_titles_group:
                imputed_titles_group[nearest_emp_title] = []
        
            imputed_titles_group[nearest_emp_title].append(index)
            df.loc[index, 'emp_title'] = nearest_emp_title
            #update_lookup_advanced('emp_title', np.nan, nearest_emp_title,'nearst mean of a job annual salary',1,[index] )  # or whatever you want to track
    for title, indices in imputed_titles_group.items():
        if indices:
            update_lookup_advanced('emp_title', np.nan, title, 'nearest mean of a job annual salary', 1, indices)    
    
    from sklearn.impute import KNNImputer
    # Step 1: Select the relevant features for imputation
    columns_for_imputation = ['emp_length', 'tot_cur_bal', 'avg_cur_bal', 'annual_inc','funded_amount']
    # Step 2: Subset the DataFrame to include only these features
    df_impute = df[columns_for_imputation]
    # Step 3: Initialize KNN imputer (k=5 or choose based on your preference)
    imputer = KNNImputer(n_neighbors=5)
    # Step 4: Perform imputation on the entire subset
    df_imputed = pd.DataFrame(imputer.fit_transform(df_impute), columns=columns_for_imputation)
    # Step 5: Replace only the missing values in the original emp_length column
    missing_indices = df[df['emp_length'].isnull()].index
    df['emp_length'] = np.where(df['emp_length'].isnull(), np.round(df_imputed['emp_length']), df['emp_length'])
    df['emp_length'].replace(10,11,inplace=True)
    df['emp_length'].replace(0,0.5,inplace=True)
    val=df['emp_length'].unique()
    
    tmp=df.loc[missing_indices,'emp_length']
    
    for v in val:
        imputed_indices = tmp[tmp == v].index.tolist()
        if(imputed_indices):
            update_lookup_advanced('emp_length', np.nan, v,'KNN',1,imputed_indices )  # or whatever you want to track
        
    return df


def handle_outliers(df):

    def cap_floor_iqr(df, column):
        # Calculate the IQR
        Q1 = df[column].quantile(0.25)
        Q3 = df[column].quantile(0.75)
        IQR = Q3 - Q1
        # Calculate the lower and upper bounds
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR
        #lower_bound = df[column].quantile(0.1)
        #upper_bound = df[column].quantile(0.9)
        # Cap the values
        original_values = df[(df[column] < lower_bound) | (df[column] > upper_bound)][column]

        x= df[column]
        #print(column)
        #print(x.mean())
        df[column] = df[column].clip(lower=lower_bound, upper=upper_bound)
        #print(column)
        #print(df[column].mean())
        
        capped_values = df.loc[original_values.index, column]
        for i in range(len(original_values)):
            # Get the index for the current value
            index = original_values.index[i]
            # Determine if the value was capped by the lower or upper bound
            if capped_values.iloc[i] <= lower_bound:
                reason = 'lower bound'
            else :
                reason = 'upper bound'
            # Update the lookup table with the original and capped values, including the reason
            update_lookup_advanced(column, original_values.iloc[i], capped_values.iloc[i], f'iqr and capping: {reason}', 1, [index])

        # Return the modified DataFrame and the bounds (optional)
        return df
    
    # Apply IQR-based capping/flooring
    columns = [ 'annual_inc_joint', 'avg_cur_bal', 'tot_cur_bal', 'loan_amount', 'funded_amount', 'int_rate','annual_inc']
    
    df_filtered = df[df['annual_inc_joint'] != 0].copy()  # Filter for non-zero values
    df_zeros = df[df['annual_inc_joint'] == 0]

    for col in columns:
        if col == 'annual_inc_joint':
            df_filtered = cap_floor_iqr(df_filtered, col)
            df = pd.concat([df_filtered, df_zeros])
        else:
            df = cap_floor_iqr(df, col)
    return df
def add_new_col(df):
    # Ensure the 'issue_date' column is in datetime format
    df['issue_date'] = pd.to_datetime(df['issue_date'])
    
    # Create the 'month_number' column
    df['month_number'] = df['issue_date'].dt.month
    
    df['installment_per_month']=df['loan_amount']*( (df['int_rate']/12*((1+df['int_rate']/12)**df['term']))/(((1+df['int_rate']/12)**df['term'])-1)     )
    
    # First, set salary_can_cover for individual applications
    #df['salary_can_cover'] = ((df['annual_inc'] / 12) ) >= df['installment_per_month']
    
    # Then, update salary_can_cover for joint applications
    #df.loc[df['type'] == 'joint', 'salary_can_cover'] = (
    #(df.loc[df['type'] == 'joint', 'annual_inc_joint'] / 12) >= df.loc[df['type'] == 'joint', 'installment_per_month'])
    # 3. Set salary_can_cover for individual applications
    df['salary_can_cover'] = ((df['annual_inc'] / 12) * df['term']) >= df['loan_amount']
    
    # 4. Update salary_can_cover for joint applications
    df.loc[df['type'] == 'joint', 'salary_can_cover'] = (
        (df.loc[df['type'] == 'joint', 'annual_inc_joint'] / 12) * df.loc[df['type'] == 'joint', 'term'] >= df.loc[df['type'] == 'joint', 'loan_amount']
    )
        # Convert the specified column to string for easier comparison
    original_values = df['grade'].astype(str)  
    # Define bins and labels for the grading system
    bins = [0, 5, 10, 15, 20, 25, 30, 35]  # Adjust these according to your needs
    labels = ['A', 'B', 'C', 'D', 'E', 'F', 'G']  # Adjust these according to your needs
    # Create a new column 'grade' using pd.cut()
    df['grade'] = pd.cut(df['grade'], bins=bins, labels=labels, right=True)
    
    # Get unique original values
    unique = original_values.unique()
    for value in unique:
        indices = original_values[original_values == value].index.to_list()
        # Ensure there are indices to avoid errors
        if indices:
            # Correctly access the 'grade' column
            grouped_grade = df.loc[indices[0], 'grade']  # Get the first value as they are all the same
            # Update the lookup table
            update_lookup_advanced('grade', value, grouped_grade, 'grading_bins_applied', 1, indices)
    
    
        
    # Display the updated DataFrame
    # Check for unique values in the specified columns
    
    return df

def encoding(df):
    #home_ownership,verification_status,loan_status,grade can be used ## Label Encoding as shown
    home_ownership_order = {'own': 4, 'mortgage': 3, 'rent': 2, 'any': 1}
    verification_status_order = {'source verified': 2, 'verified': 3, 'not verified': 1}
    loan_status_order = { 'fully paid': 6, 'current': 5,  'in grace period': 4,  'late (16-30 days)': 3, 'late (31-120 days)': 2,   'charged off': 1}
    lettergrade_order = {  'A': 7,  'B': 6,  'C': 5,  'D': 4,  'E': 3,   'F': 2,   'G': 1}
    # Encoding home_ownership
    df['home_ownership_encoded'] = df['home_ownership'].map(home_ownership_order)
    for value, encoded_value in home_ownership_order.items():
        indices = df[df['home_ownership'] == value].index.tolist()
        update_lookup_advanced('home_ownership_encoded', value, encoded_value, 'home ownership encoding', 1, indices)
    
    # Encoding verification_status
    df['verification_status_encoded'] = df['verification_status'].map(verification_status_order)
    for value, encoded_value in verification_status_order.items():
        indices = df[df['verification_status'] == value].index.tolist()
        update_lookup_advanced('verification_status_encoded', value, encoded_value, 'verification status encoding', 1, indices)
    
    # Encoding loan_status
    df['loan_status_encoded'] = df['loan_status'].map(loan_status_order)
    for value, encoded_value in loan_status_order.items():
        indices = df[df['loan_status'] == value].index.tolist()
        update_lookup_advanced('loan_status_encoded', value, encoded_value, 'loan status encoding', 1, indices)
    
    # Encoding letter_grade
    df['grade_encoded'] = df['grade'].map(lettergrade_order)
    for value, encoded_value in lettergrade_order.items():
        indices = df[df['grade'] == value].index.tolist()
        update_lookup_advanced('grade_encoded', value, encoded_value, 'grade encoding', 1, indices)

  
    #for emp_title can not onehot encode all so taje jobs appear than 5 times(can change it easily)
    def calculate_top_categories(df, variable, how_many):
        return [x for x in df[variable].value_counts().sort_values(ascending=False).head(how_many).index]
    # Function to manually encode the most frequent values in a categorical feature.
    def one_hot_encode(df, variable, top_x_labels):
        for label in top_x_labels:
            df[variable + '_' + label] = np.where(df[variable] == label, 1, 0)
    # Step 1: Calculate the top 5 most frequent job titles in 'emp_title'
    top_emp_titles = calculate_top_categories(df, 'emp_title', 568)
    # Step 2: Manually one-hot encode these job titles
    one_hot_encode(df, 'emp_title', top_emp_titles)
    #regular onehot for 'addr_state', 'type', 'purpose' as cannot make them label encoding
    df_e = pd.get_dummies(df[['addr_state', 'type', 'purpose']], drop_first=True)
    df_final = pd.concat([df, df_e], axis=1)
    df=df_final
    return df



def normcoxbox(df):
    # Create a mask for non-zero values
    non_zero_mask = df['annual_inc_joint'] != 0
    # Initialize the Z-Score scaler
    scaler = StandardScaler()
    # Normalize only the non-zero values
    df.loc[non_zero_mask, 'annual_inc_joint'] = scaler.fit_transform(df.loc[non_zero_mask, ['annual_inc_joint']])
    # Normalize other columns as previously discussed
    
    columns_to_normalize_boxcox = ['avg_cur_bal',   'tot_cur_bal',     'loan_amount',  'funded_amount', 'annual_inc',   'int_rate',    'installment_per_month'  ]
    
    
        # Applying Z-Score Standardization to other columns
    #df[columns_to_normalize_z_score] = scaler.fit_transform(df[columns_to_normalize_z_score])
    
    # Applying Box-Cox Transformation for the other columns
    for col in columns_to_normalize_boxcox:
        df[col], _ = stats.boxcox(df[col])  # No need to adjust since there are no negatives or zeros

    # Select the columns you want to visualize with KDE plots
    
    
    return df

def minmax(df):
    # Create a mask for non-zero values
    non_zero_mask = df['annual_inc_joint'] != 0
    
    # Initialize the Min-Max scaler
    minmax_scaler = MinMaxScaler()
    
    # Normalize only the non-zero values for 'annual_inc_joint'
    df.loc[non_zero_mask, 'annual_inc_joint'] = minmax_scaler.fit_transform(df.loc[non_zero_mask, ['annual_inc_joint']])
    
    # Normalize other columns as previously discussed
    columns_to_normalize = [
        'annual_inc', 
        'int_rate',  
        'installment_per_month',
        'avg_cur_bal', 
        'tot_cur_bal',   
        'loan_amount', 
        'funded_amount'
    ]

    # Applying Min-Max normalization to the other columns
    df[columns_to_normalize] = minmax_scaler.fit_transform(df[columns_to_normalize])
    
    # Now df is ready with normalized columns
    #print(df[columns_to_normalize + ['annual_inc_joint']].head())
    
    
    return df
#bonus part 2
def bonus_state_names(df):
    r = requests.get('https://www23.statcan.gc.ca/imdb/p3VD.pl?Function=getVD&TVD=53971')

# Parsing the HTML
    soup = BeautifulSoup(r.content, 'html.parser')

# Find the tbody element containing the data
    tbody = soup.find('tbody')
    rows = soup.find_all('td')
     # Initialize lists to store names and abbreviations
    state_names = []
    state_abbrs = []
    for row in rows:
        if row.get('headers')[1]=='un_4':
            state_names.append(row.text.strip())
        if row.get('headers')[1]=='un_2':
            state_abbrs.append(row.text.strip())
    state_mapping = {}
    # Fill the dictionary using a for loop
    for i in range(len(state_names)):
        state_mapping[state_names[i].lower()] = state_abbrs[i]
    df['state_name'] = df['addr_state'].map(state_mapping)
    return df

    