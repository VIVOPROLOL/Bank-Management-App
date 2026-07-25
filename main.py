import streamlit as st
import pandas as pd
import plotly.express as px
import json
import os


st.set_page_config(page_title="Finance Tracker App", page_icon="💰", layout="wide")

category_file = "categories.json"

if "categories" not in st.session_state:
    st.session_state.categories = {
        "Uncategorized": []
        }

if os.path.exists(category_file):
    with open(category_file, "r") as f:
        st.session_state.categories = json.load(f)

def save_categories():
    with open(category_file, "w") as f:
        json.dump(st.session_state.categories, f)

def categorize_transactions(dataframe):
    dataframe["Category"] = "Uncategorized"

    for categories, keywords in st.session_state.categories.items():
        if categories == "Uncategorized" or not keywords:
            continue

        lowered_keywords = [keyword.lower().strip() for keyword in keywords]

        for idx, row in dataframe.iterrows():
            details = row["Description"].lower().strip()
            if details in lowered_keywords:
                dataframe.at[idx, "Category"] = categories

    return dataframe
    

def load_transactions(file):
    try:
        dataframe = pd.read_csv(file)
        dataframe.columns = [col.strip() for col in dataframe.columns]

        dataframe["Amount"] = dataframe["Amount"].astype(str).str.replace(",", "").astype(float)
        dataframe["Balance"] = dataframe["Balance"].astype(str).str.replace(",", "").astype(float)


        st.write(dataframe)
        
        return categorize_transactions(dataframe)
    except Exception as error:
        st.error(f"Error occured while processing the file: {str(error)}")
        return None
    
def add_keyword_to_category(category, keyword):
    keyword = keyword.strip()
    if keyword and keyword not in st.session_state.categories[category]:
        st.session_state.categories[category].append(keyword)
        save_categories()
        return True
    
    return False


def main():
    st.title("Finance Tracker App")

    uploaded_file = st.file_uploader("Upload your transaction csv file", type=["csv"])

    if uploaded_file is not None:
        dataframe = load_transactions(uploaded_file) 

        if dataframe is not None:
            debit = dataframe[dataframe["Transaction Type"] == "Debit"].copy()
            credit = dataframe[dataframe["Transaction Type"] == "Credit"].copy()

            st.session_state.debit = debit.copy()

            tab1, tab2 = st.tabs(["Expenses (Debits)", "Payments (Credits)"])
            with tab1:
                new_category = st.text_input("New Category Name")
                add_button = st.button("Add Category")

                if add_button and new_category:
                    if new_category not in st.session_state.categories:
                        st.session_state.categories[new_category] = []
                        save_categories()
                        st.rerun()

                st.session_state.debit["Date"] = pd.to_datetime(st.session_state.debit["Date"], format="%d-%m-%Y")

                st.subheader("Your Expenses")
                edit = st.data_editor(
                    st.session_state.debit[["Date", "Description", "Amount", "Balance", "Category"]],
                    column_config={
                        "Date": st.column_config.DateColumn("Date", format="DD/MM/YYYY"),
                        "Amount": st.column_config.NumberColumn("Amount", format="%.2f INR"),
                        "Category": st.column_config.SelectboxColumn(
                            "Category",
                            options=list(st.session_state.categories.keys())
                        )
                    },
                    hide_index=True,
                    use_container_width=True,
                    key="Category_Editor"
                )

                st.subheader("Set budgets per Category")
                if "budgets" not in st.session_state:
                    st.session_state.budgets = {}
                for cat in st.session_state.categories.keys():
                    default = st.session_state.budgets.get(cat, 0.0)
                    budget = st.number_input(
                        f"Budget for {cat}",
                        min_value=0.0,
                        value=float(default),
                        step = 100.0,
                        key=f"budget_{cat}"
                    )
                    st.session_state.budgets[cat] = budget

                if st.button("Save Budgets"):
                    st.success("Budgets saved successfully!")

                save = st.button("Apply Changes", type="primary")
                if save:
                    for idx, row in edit.iterrows():
                        new_category = row["Category"]
                        if row["Category"] == st.session_state.debit.at[idx, "Category"]:
                            continue
                        
                        details = row["Description"]
                        st.session_state.debit.at[idx, "Category"] = new_category
                        add_keyword_to_category(new_category, details)
                
                st.subheader("Expense Summary")
                category_total = st.session_state.debit.groupby("Category")["Amount"].sum().reset_index()
                
                st.subheader("Budget Progress")
                for idx, row in category_total.iterrows():
                    cat = row["Category"]
                    spent = row["Amount"]
                    budget = st.session_state.budgets.get(cat, 0.0)
                    if budget > 0:
                        percent = min(spent/ budget * 100, 100)
                        st.progress(percent, text=f"{cat}: {spent:.2f} INR / {budget:.2f} INR")
                        if spent > budget:
                            st.warning(f"You have exceeded your budget for {cat} by {spent - budget:.2f} INR")
                    
                    else:
                        st.info(f"No budget set for {cat}")
                category_total = category_total.sort_values("Amount", ascending=False)

                st.dataframe(
                    category_total,
                    column_config={
                        "Amount": st.column_config.NumberColumn("Amount", format="%.2f INR")
                    },
                    use_container_width=True,
                    hide_index=True
                             
                             )
                
                chart = px.pie(
                    category_total,
                    values="Amount",
                    names="Category",
                    title="Expenses by Category",
                )
                st.plotly_chart(chart, use_container_width=True)
                
                st.subheader("Expenses Over Time")
                
                time_agg = st.selectbox(
                    "Time Aggregation",
                    ["Daily", "Weekly"],
                    key="time_aggregation"
                )

                debit_for_chart = st.session_state.debit.copy()
                debit_for_chart["Date"] = pd.to_datetime(debit_for_chart["Date"])
                
                if time_agg == "Daily":
                    daily_expenses = debit_for_chart.groupby(debit_for_chart["Date"].dt.date)["Amount"].sum().reset_index()
                    daily_expenses.columns = ["Date", "Total_Amount"]
                    daily_expenses["Date"] = pd.to_datetime(daily_expenses["Date"])
                    
                    line_chart = px.line(
                        daily_expenses,
                        x="Date",
                        y="Total_Amount",
                        title="Daily Expenses Trend",
                        labels={"Total_Amount": "Amount (INR)", "Date": "Date"},
                        markers=True
                    )
                    line_chart.update_traces(line_color="#ff6b6b")
                    
                else:  # Weekly
                    # Group by week for weekly expenses
                    debit_for_chart["Week"] = debit_for_chart["Date"].dt.to_period('W').apply(lambda r: r.start_time)
                    weekly_expenses = debit_for_chart.groupby("Week")["Amount"].sum().reset_index()
                    weekly_expenses.columns = ["Week", "Total_Amount"]
                    
                    line_chart = px.line(
                        weekly_expenses,
                        x="Week",
                        y="Total_Amount",
                        title="Weekly Expenses Trend",
                        labels={"Total_Amount": "Amount (INR)", "Week": "Week Starting"},
                        markers=True
                    )
                    line_chart.update_traces(line_color="#4ecdc4")
                
                # Customize the line chart appearance
                line_chart.update_layout(
                    xaxis_title="Time Period",
                    yaxis_title="Amount (INR)",
                    hovermode="x unified"
                )
                
                st.plotly_chart(line_chart, use_container_width=True)
                
                # Add category-wise line chart option
                st.subheader("Expenses by Category Over Time")
                
                # Multi-select for categories
                selected_categories = st.multiselect(
                    "Select Categories to Display",
                    options=list(st.session_state.categories.keys()),
                    default=list(st.session_state.categories.keys())[:3],  # Default to first 3 categories
                    key="category_selection"
                )
                
                if selected_categories:
                    # Filter data for selected categories
                    filtered_data = debit_for_chart[debit_for_chart["Category"].isin(selected_categories)]
                    
                    if time_agg == "Daily":
                        # Group by date and category for daily expenses
                        category_daily = filtered_data.groupby([filtered_data["Date"].dt.date, "Category"])["Amount"].sum().reset_index()
                        category_daily.columns = ["Date", "Category", "Amount"]
                        category_daily["Date"] = pd.to_datetime(category_daily["Date"])
                        
                        category_line_chart = px.line(
                            category_daily,
                            x="Date",
                            y="Amount",
                            color="Category",
                            title="Daily Expenses by Category",
                            labels={"Amount": "Amount (INR)", "Date": "Date"},
                            markers=True
                        )
                        
                    else:  # Weekly
                        # Group by week and category for weekly expenses
                        filtered_data["Week"] = filtered_data["Date"].dt.to_period('W').apply(lambda r: r.start_time)
                        category_weekly = filtered_data.groupby(["Week", "Category"])["Amount"].sum().reset_index()
                        category_weekly.columns = ["Week", "Category", "Amount"]
                        
                        category_line_chart = px.line(
                            category_weekly,
                            x="Week",
                            y="Amount",
                            color="Category",
                            title="Weekly Expenses by Category",
                            labels={"Amount": "Amount (INR)", "Week": "Week Starting"},
                            markers=True
                        )
                    
                    # Customize the category line chart
                    category_line_chart.update_layout(
                        xaxis_title="Time Period",
                        yaxis_title="Amount (INR)",
                        hovermode="x unified",
                        legend_title="Category"
                    )
                    
                    st.plotly_chart(category_line_chart, use_container_width=True)

            with tab2:
                st.subheader("Payments Summary")
                total_payments = credit["Amount"].sum()
                st.metric("Total Payments", f"{total_payments:.2f} INR")
                st.write(credit)

main()   