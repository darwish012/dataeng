from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime
import os
import pandas as pd
import warnings
import utils
from sqlalchemy import create_engine
import plotly.express as px 
from dash import Dash, dcc, html
from airflow.utils.dates import days_ago

warnings.filterwarnings("ignore")

def read_csv_file(input_file_path):
    df = pd.read_csv(input_file_path)
    df.to_csv("/opt/airflow/data/raw_data.csv", index=False)
    print("Raw data read and saved.")

def clean_and_process_data(input_file_path, cleaned_file_path, lookup_file_path):
    df = pd.read_csv(input_file_path)

    # Step 2: Clean data
    df = utils.clean_dataframe(df)

    # Step 3: Handle missing values
    df = utils.missing_values(df)

    # Step 4: Handle outliers
    utils.lookup_dict_extra = utils.lookup_dict.copy()
    utils.lookup_dict = {'column': [], 'original': [], 'imputed': [], 'imputing_method': [], 'ids_needed': [], 'ids': []}
    df = utils.handle_outliers(df)
    tmp = utils.lookup_dict.copy()
    utils.lookup_dict = utils.lookup_dict_extra.copy()
    utils.lookup_dict_extra = tmp.copy()

    # Step 5: Add new columns
    df = utils.add_new_col(df)

    # Step 6: Encode data
    df = utils.encoding(df)

    # Step 7: Normalize data
    df = utils.normcoxbox(df)
    df = utils.minmax(df)
    df = utils.bonus_state_names(df)

    # Save cleaned data
    df.to_csv(cleaned_file_path, index=False)

    # Create and save the lookup table
    df_lookup = pd.DataFrame(utils.lookup_dict)
    df_lookup_extra = pd.DataFrame(utils.lookup_dict_extra)
    combined_df = pd.concat([df_lookup, df_lookup_extra], ignore_index=False)
    combined_df.to_csv(lookup_file_path, index=False)

    print("Data cleaned, processed, and saved successfully.")

def save_to_csv():
    print("Data already saved to CSV during the cleaning process.")

def upload_to_postgres(cleaned_file_path, lookup_file_path):
    engine = create_engine("postgresql://root:root@pgdatabase:5432/fintech")
    engine.connect()
    try:
        cleaned_df = pd.read_csv(cleaned_file_path)
        cleaned_df.to_sql("fintech_dataset", con=engine, if_exists="fail", index=False)
        lookup_df = pd.read_csv(lookup_file_path)
        lookup_df.to_sql("lookup_table", con=engine, if_exists="fail", index=False)
        print("Data uploaded to PostgreSQL successfully.")
    except Exception as e:
        print("Tables already exist or upload failed:", e)

def generate_dashboard(RAW_FILE_PATH):
    
    df = pd.read_csv(RAW_FILE_PATH)
       
    

    def rename_columns(df):
        df.columns = df.columns.str.lower()
        df.columns = [col.replace(' ', '_') for col in df.columns]
    
    rename_columns(df)

    def histogram(df):
        fig = px.histogram(df, x="int_rate")
        return fig

    def bar(df):
        counts = df['purpose'].value_counts().reset_index()
        counts.columns = ['purpose', 'count']
        fig = px.bar(counts, x='purpose', y='count')
        fig.update_layout(xaxis_title="purpose", yaxis_title="count")
        return fig

    def plot_corr_int_rate_grade(df):
        corr = df[['grade', 'int_rate']].corr().iloc[0, 1]
        fig = px.scatter(df, x='grade', y='int_rate', title=f'Correlation Between Interest Rate and Grade\nCorrelation: {corr:.2f}')
        fig.update_layout(xaxis_title='Grade', yaxis_title='Interest Rate (%)')
        return fig

    def plot_loan_amount_by_home_ownership(df):
        fig = px.box(df, x='home_ownership', y='loan_amount')
        fig.update_layout(xaxis_title='Home Ownership', yaxis_title='Loan Amount ($)', xaxis_tickangle=45)
        return fig

    def plot_loan_amount_trend_over_time(df):
        df['issue_date'] = pd.to_datetime(df['issue_date'])
        loan_trend = df.groupby(df['issue_date'].dt.to_period('M'))['loan_amount'].mean().reset_index()
        loan_trend['issue_date'] = loan_trend['issue_date'].dt.to_timestamp()
        fig = px.line(loan_trend, x='issue_date', y='loan_amount', labels={'issue_date': 'Issue Date', 'loan_amount': 'Average Loan Amount ($)'})
        fig.update_layout(xaxis_title='Issue Date', yaxis_title='Average Loan Amount ($)', xaxis_tickformat='%Y-%m', xaxis_tickangle=45)
        return fig

    def heatmap(df):
        numeric_df = df.select_dtypes(include=['int64', 'float64'])
        corr_matrix = numeric_df.corr()
        fig = px.imshow(corr_matrix, text_auto=True, aspect="auto", color_continuous_scale="YlGnBu")
        fig.update_layout(xaxis_title='', yaxis_title='', coloraxis_showscale=True)
        return fig

    app = Dash()
    app.layout = html.Div([
        html.H1("Milestone 4 Dashboard", style={'text-align': 'center'}),
        html.Br(),
        html.Div(),
        html.H1("Int Rate Histogram", style={'text-align': 'center'}),
        dcc.Graph(figure=histogram(df)),
        html.Br(),
        html.Div(),
        html.H1("Most Common Loan Purposes Bar Graph", style={'text-align': 'center'}),
        dcc.Graph(figure=bar(df)),
        html.Br(),
        html.Div(),
        html.H1("Correlation Between Interest Rate and Grade", style={'text-align': 'center'}),
        dcc.Graph(figure=plot_corr_int_rate_grade(df)),
        html.Br(),
        html.Div(),
        html.H1("Loan Amount by Home Ownership", style={'text-align': 'center'}),
        dcc.Graph(figure=plot_loan_amount_by_home_ownership(df)),
        html.Br(),
        html.Div(),
        html.H1("Average Loan Amount Over Time", style={'text-align': 'center'}),
        dcc.Graph(figure=plot_loan_amount_trend_over_time(df)),
        html.Br(),
        html.Div(),
        html.H1("Correlation Heatmap", style={'text-align': 'center'}),
        dcc.Graph(figure=heatmap(df))
    ])
    app.run_server( host='0.0.0.0',debug=False)
# DAG Definition
default_args = {
    'depends_on_past': False,
    'start_date': days_ago(2),
    'retries': 1,
    'catchup': False
}

with DAG(
    dag_id="data_pipeline_M4",
    default_args=default_args,
    schedule_interval=None
) as dag:

    task_read_csv_file = PythonOperator(
        task_id="read_csv_file",
        python_callable=read_csv_file,
        op_kwargs={"input_file_path": "/opt/airflow/data/fintech_data_12_52_5930.csv"}
    )

    task_clean_and_process_data = PythonOperator(
        task_id="clean_and_process_data",
        python_callable=clean_and_process_data,
        op_kwargs={
            "input_file_path": "/opt/airflow/data/raw_data.csv",
            "cleaned_file_path": "/opt/airflow/data/result_data/fintech_data_IET_P2_52_5930_clean.csv",
            "lookup_file_path": "/opt/airflow/data/result_data/combined_lookup_data_52_5930.csv"
        }
    )

    task_save_to_csv = PythonOperator(
        task_id="save_to_csv",
        python_callable=save_to_csv
    )

    task_upload_to_postgres = PythonOperator(
        task_id="upload_to_postgres",
        python_callable=upload_to_postgres,
        op_kwargs={
            "cleaned_file_path": "/opt/airflow/data/result_data/fintech_data_IET_P2_52_5930_clean.csv",
            "lookup_file_path": "/opt/airflow/data/result_data/combined_lookup_data_52_5930.csv"
        }
    )

    task_generate_dashboard = PythonOperator(
        task_id="generate_dashboard",
        python_callable=generate_dashboard,
        op_kwargs={"RAW_FILE_PATH": "/opt/airflow/data/raw_data.csv"}
    )

    task_read_csv_file >> task_clean_and_process_data >> task_save_to_csv >> task_upload_to_postgres >> task_generate_dashboard
