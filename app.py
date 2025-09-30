import streamlit as st
import pandas as pd
from openai import OpenAI
import json
import os
from dotenv import load_dotenv

# Load the API key from the .env file
load_dotenv()
API_KEY = os.getenv("OPENAI_API_KEY")
# Title of the app
st.title("📏 Stock Length Cutting Optimizer")

# Step 1: Upload Excel file
uploaded_file = st.file_uploader("Upload your Excel file", type=['xlsx', 'xls'])

# Step 2: Get stock length from user (default 20 feet = 240 inches)
stock_length = st.number_input("Enter your stock length (inches):", min_value=1.0, value=240.0)

# Only proceed if file is uploaded
if uploaded_file is not None:

    # Read the TKO-1 sheet
    df = pd.read_excel(uploaded_file, sheet_name='TKO-1')

    # Automatically extract with LLM
    with st.spinner("🤖 ChatGPT is analyzing your file..."):

        # Convert dataframe to text for the LLM
        df_text = df.to_string()

        # Create OpenAI client
        client = OpenAI(api_key=API_KEY)

        # Ask ChatGPT to extract the data
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system",
                 "content": "You are a helpful assistant that extracts dimensions from Excel data. Return the data as a JSON array with objects containing 'length', 'width', and 'quantity' fields. Only include rows that have all three values."},
                {"role": "user",
                 "content": f"Extract the Width, Height, and Qty columns from this data. Width and Height are dimensions in inches. Return as JSON array:\n\n{df_text}"}
            ]
        )

        # Get the response
        llm_response = response.choices[0].message.content

        # Try to parse the JSON
        try:
            # Extract JSON from response (sometimes LLM adds text around it)
            json_start = llm_response.find('[')
            json_end = llm_response.rfind(']') + 1
            json_str = llm_response[json_start:json_end]

            extracted_data = json.loads(json_str)

            # Store in session state so it persists
            st.session_state['extracted_data'] = extracted_data
            st.success("✅ Data extracted successfully!")

        except Exception as e:
            st.error(f"Error parsing AI response: {e}")
            st.write("AI Response:", llm_response)

# Show editable data if it exists
if 'extracted_data' in st.session_state:

    st.write("### ✏️ Review and Edit Extracted Data:")

    # Create editable dataframe
    edit_df = pd.DataFrame(st.session_state['extracted_data'])

    # Let user edit the data
    edited_df = st.data_editor(edit_df, num_rows="dynamic")

    # Button to calculate efficiency
    if st.button("📊 Calculate Cutting Efficiency"):

        st.write("### 🔧 IGR Quick Cut")


        # Function to calculate efficiency for a given set of dimensions
        def calculate_efficiency(parts_list, stock_len):
            """
            Calculate how efficiently we can cut parts from stock length.
            parts_list: list of cut lengths we need to make
            stock_len: length of stock material
            Returns: efficiency percentage
            """
            # Sort parts from largest to smallest (helps with packing)
            parts_list = sorted(parts_list, reverse=True)

            # Simple greedy algorithm: fit as many parts as possible per stock
            stocks_used = 0
            current_stock_remaining = 0

            for part_length in parts_list:
                # If part doesn't fit in current stock, start a new one
                if part_length > current_stock_remaining:
                    stocks_used += 1
                    current_stock_remaining = stock_len

                # Cut the part from current stock
                current_stock_remaining -= part_length

            # Calculate efficiency
            total_material_needed = sum(parts_list)
            total_material_used = stocks_used * stock_len
            efficiency = (total_material_needed / total_material_used) * 100

            return efficiency, stocks_used


        # Generate all combinations with ±2 inches in 0.5 increments
        best_efficiency = 0
        worst_efficiency = 100
        best_combo = None
        worst_combo = None

        # For each row in the edited data
        for index, row in edited_df.iterrows():
            length = row['length']
            width = row['width']
            quantity = row['quantity']

            # Generate variations: ±2 inches in 0.5 steps
            length_variations = [length + i * 0.5 for i in range(-4, 5)]  # -2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2
            width_variations = [width + i * 0.5 for i in range(-4, 5)]

            # Try all combinations
            for test_length in length_variations:
                for test_width in width_variations:

                    # Create list of all cuts needed
                    cuts_needed = []
                    cuts_needed.extend([test_length] * quantity)  # Add 'quantity' pieces of length
                    cuts_needed.extend([test_width] * quantity)  # Add 'quantity' pieces of width

                    # Calculate efficiency for this combination
                    efficiency, stocks = calculate_efficiency(cuts_needed, stock_length)

                    # Track best and worst
                    if efficiency > best_efficiency:
                        best_efficiency = efficiency
                        best_combo = {
                            'length': test_length,
                            'width': test_width,
                            'stocks_used': stocks,
                            'efficiency': efficiency
                        }

                    if efficiency < worst_efficiency:
                        worst_efficiency = efficiency
                        worst_combo = {
                            'length': test_length,
                            'width': test_width,
                            'stocks_used': stocks,
                            'efficiency': efficiency
                        }

        # Display results
        st.write("---")
        st.write("## 📊 Results:")
        st.write("*Analyzing ±2 inches in 0.5 inch increments*")

        col1, col2 = st.columns(2)

        with col1:
            st.write("### ✅ BEST Case:")
            st.metric("Efficiency", f"{best_efficiency:.1f}%")
            st.write(f"**Length:** {best_combo['length']:.1f}\"")
            st.write(f"**Width:** {best_combo['width']:.1f}\"")
            st.write(f"**Stocks needed:** {best_combo['stocks_used']}")

        with col2:
            st.write("### ⚠️ WORST Case:")
            st.metric("Efficiency", f"{worst_efficiency:.1f}%")
            st.write(f"**Length:** {worst_combo['length']:.1f}\"")
            st.write(f"**Width:** {worst_combo['width']:.1f}\"")
            st.write(f"**Stocks needed:** {worst_combo['stocks_used']}")

        st.write(f"\n**Efficiency Range:** {worst_efficiency:.1f}% - {best_efficiency:.1f}%")