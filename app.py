import streamlit as st
import pandas as pd
import altair as alt  # <--- Added Altair for better charts
from bs4 import BeautifulSoup

# --- 1. PROCESSING ENGINE (Same as before) ---
# PE and NSTP courses are left out of the GWA
EXCLUDED_COURSES = r'^(?:PE|NSTP)(?![A-Za-z])'

def parse_csrs_file(uploaded_file):
    soup = BeautifulSoup(uploaded_file, 'lxml')
    student_info = {}
    info_table = soup.find('table', class_='form')
    if info_table:
        for row in info_table.find_all('tr'):
            cols = row.find_all('td')
            if len(cols) == 2:
                key = cols[0].get_text(strip=True).replace(':', '')
                val = cols[1].get_text(strip=True)
                student_info[key] = val

    all_grades = []
    grade_tables = soup.find_all('table', class_='list')
    for table in grade_tables:
        headers = [th.get_text(strip=True) for th in table.find_all('th')]
        for row in table.find_all('tr'):
            if row.find('th'): continue
            cols = row.find_all('td')
            if not cols: continue
            row_data = {headers[i]: col.get_text(strip=True) for i, col in enumerate(cols) if i < len(headers)}
            all_grades.append(row_data)

    return student_info, pd.DataFrame(all_grades)

def calculate_gwa(df):
    df['Units_Calc'] = pd.to_numeric(df['Units'], errors='coerce')
    df['Grade_Calc'] = pd.to_numeric(df['Grade'], errors='coerce')
    df['Is_Included'] = ~df['Course'].str.contains(EXCLUDED_COURSES, case=False, regex=True) & df['Grade_Calc'].notna()
    df['Weighted_Grade'] = df['Grade_Calc'] * df['Units_Calc']

    sem_groups = df.groupby(['Year', 'Semester'], sort=False)
    sem_data = []
    for (year, sem), group in sem_groups:
        valid = group[group['Is_Included']]
        total_units = valid['Units_Calc'].sum()
        weighted_sum = valid['Weighted_Grade'].sum()
        gwa = weighted_sum / total_units if total_units > 0 else float('nan')
        
        # Shorten semester names for cleaner graphs (Optional)
        short_sem = "1st Sem" if "FIRST" in sem else "2nd Sem" if "SECOND" in sem else "Midsem"
        term_label = f"{year} {short_sem}" 

        sem_data.append({
            'Year': year, 
            'Semester': sem, 
            'Term': term_label, # Cleaner label for X-axis
            'Units': total_units, 
            'GWA': gwa
        })
    
    df_sem = pd.DataFrame(sem_data)
    valid_all = df[df['Is_Included']]
    total_units_cum = valid_all['Units_Calc'].sum()
    weighted_sum_cum = valid_all['Weighted_Grade'].sum()
    overall_gwa = weighted_sum_cum / total_units_cum if total_units_cum > 0 else float('nan')

    return df, df_sem, overall_gwa

def honor_status(gwa):
    if pd.isna(gwa): return "Not yet available"
    if gwa <= 1.20: return "Summa Cum Laude Standing"
    if gwa <= 1.45: return "Magna Cum Laude Standing"
    if gwa <= 1.75: return "Cum Laude Standing"
    return "Good Standing"

def what_if_gwa(df, added):
    # Adds hypothetical courses to the counted ones without changing the real data
    units = pd.to_numeric(added['Units'], errors='coerce')
    grade = pd.to_numeric(added['Grade'], errors='coerce')
    is_pe_nstp = added['Course'].fillna('').str.strip().str.contains(EXCLUDED_COURSES, case=False, regex=True)
    use = units.gt(0) & grade.notna() & ~is_pe_nstp
    real = df[df['Is_Included']]
    total_units = real['Units_Calc'].sum() + units[use].sum()
    weighted = real['Weighted_Grade'].sum() + (units[use] * grade[use]).sum()
    gwa = weighted / total_units if total_units > 0 else float('nan')
    return gwa, int(use.sum()), int(is_pe_nstp.sum())

# --- 2. THE USER INTERFACE ---
st.set_page_config(page_title="UPMin Grade Calculator", layout="wide")

st.title("🎓 CSRS Grade Visualizer")
st.markdown("Upload your **CSRS Student.html** file to generate your academic dashboard.")

# --- NEW: Help Tooltip / Expander ---
with st.expander("ℹ️ How to save and upload your CSRS.html?"):
    st.markdown("""
    **Step-by-step guide:**
    1. Log in to your UPMin CSRS portal.
    2. Navigate to your **Grades** or **Student Profile** page.
    3. Right-click anywhere on the page and select **Save As...** (or press `Ctrl+S` / `Cmd+S`).
    4. Make sure the "Save as type" is set to **Webpage, HTML Only** or **Webpage, Complete**.
    5. Upload that saved `.html` file below!
    """)
    
    spacer1, center_col, spacer2 = st.columns([1, 2, 1])
        
    with center_col:
        # width='stretch' makes it fill the center column perfectly
        st.image("assets/tutorial.gif", caption="Visual Guide", width='stretch')

st.success(
    "🔒 **This app does not save your file or collect your information.** "
    "Your file is read in memory on Streamlit's servers, and it is cleared when you remove it or close the tab. "
    "Streamlit, which hosts the app, may keep its own visitor statistics."
)

uploaded_file = st.file_uploader("Choose your HTML file", type="html")

if uploaded_file is not None:
    try:
        info, raw_df = parse_csrs_file(uploaded_file)
        
        if raw_df.empty:
            st.error("Could not find any grades in the file.")
        else:
            processed_df, sem_df, overall_gwa = calculate_gwa(raw_df)

            # Sidebar, which can be hidden with the switch
            if not st.toggle("Hide student profile sidebar"):
                with st.sidebar:
                    st.header("🎓 Student Profile")
                    with st.container(border=True):
                        st.caption("Name")
                        st.text(info.get('Name', 'N/A'))
                        st.caption("Student number")
                        st.text(info.get('Student Number', 'N/A'))
                        st.caption("Degree Program")
                        st.text(f"{info.get('Program', 'N/A')}")

                    st.subheader("At a glance")
                    graded_terms = sem_df.dropna(subset=['GWA'])
                    st.markdown(f"**Terms with grades:** {len(graded_terms)}")
                    st.markdown(f"**Courses counted:** {int(processed_df['Is_Included'].sum())}")
                    # Underload and midsem terms (under 18 units) are not compared
                    full_terms = graded_terms[graded_terms['Units'] >= 18]
                    if not full_terms.empty:
                        best = full_terms.loc[full_terms['GWA'].idxmin()]
                        st.markdown(f"**Best term:** {best['Term']}, {best['GWA']:.4f}")
                    else:
                        st.markdown("**Best term:** No term with 18 units yet")
                    st.caption("Best term only compares terms with at least 18 counted units.")

                    st.subheader("Jump to")
                    st.markdown(
                        "- [GWA trajectory](#gwa-trajectory)\n"
                        "- [Grade history](#grade-history)\n"
                        "- [Course breakdown](#course-breakdown)\n"
                        "- [What-if GWA](#what-if-gwa)"
                    )

                    st.divider()
                    st.caption("The app's code does not save your uploaded file.")
                    st.caption("[View the source on GitHub](https://github.com/franzSazon/csrs_gradesVisualizer)")

            # Metrics
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric(label="Cumulative GWA", value="No grades yet" if pd.isna(overall_gwa) else f"{overall_gwa:.4f}")
            with col2:
                total_units = processed_df[processed_df['Is_Included']]['Units_Calc'].sum()
                st.metric(label="Total Academic Units", value=f"{total_units}")
            with col3:
                status = honor_status(overall_gwa)
                
                # Added the 'help' parameter (supports clean Markdown!)
                st.metric(
                    label="Status", 
                    value=status,
                    help=(
                        "**UP System Honor Cutoffs:**\n\n"
                        "🥇 **Summa Cum Laude:** 1.00 – 1.20\n\n"
                        "🥈 **Magna Cum Laude:** 1.20 – 1.45\n\n"
                        "🥉 **Cum Laude:** 1.45 – 1.75\n\n"
                    )
                )

            st.divider()

            # --- IMPROVED CHART SECTION ---
            st.subheader("📈 GWA Trajectory", anchor="gwa-trajectory")
            
            # We use Altair here for full control over axes
            # 1. We inverse the Y axis (scale domain) so 1.0 is at the 'top' conceptually? 
            #    Actually, standard math plots have 1.0 at bottom. 
            #    Let's stick to your request: "lowest y axis value be flat one".
            #    This means we set the domain to start specifically at 1.0.
            
            # Terms with no graded units have no GWA, so they are left off the chart
            graded_df = sem_df.dropna(subset=['GWA'])

            if graded_df.empty:
                st.info("No grades yet to plot.")
            else:
                chart = alt.Chart(graded_df).mark_line(point=True, strokeWidth=3).encode(
                    x=alt.X('Term',sort=None, axis=alt.Axis(labelAngle=0, title="Semester")), # labelAngle=0 forces horizontal
                    y=alt.Y('GWA', scale=alt.Scale(domain=[1.0, 3.0]), axis=alt.Axis(title="GWA")), # Lock axis 1.0 to 3.0
                    tooltip=['Term', 'GWA', 'Units']
                ).properties(
                    height=350
                ).interactive() # Allows zooming/panning

                st.altair_chart(chart, width='stretch')
            # ------------------------------

            # Detailed Tables
            col_left, col_right = st.columns([1, 2])
            
            with col_left:
                st.subheader("Semestral Summary")
                st.dataframe(sem_df[['Term', 'GWA', 'Units']].style.format({"GWA": "{:.4f}"}, na_rep="No grades yet"), hide_index=True)

            with col_right:
                st.subheader("Full Grade History", anchor="grade-history")
                display_cols = ['Course', 'Grade', 'Units', 'Year', 'Semester']
                st.dataframe(processed_df[display_cols], hide_index=True, width='stretch')

            st.divider()
            st.subheader("📅 Course Breakdown by Term", anchor="course-breakdown")
            st.markdown("Expand each semester to see the specific subjects and your term GWA.")
            st.info("Highlighted rows are not counted in the GWA. As well as courses without a numeric grade (INC, DRP or etc.)")

            # We use groupby to loop through every unique Year + Semester combo
            # sort=False ensures it keeps the chronological order from the original HTML
            for (year, sem), group in processed_df.groupby(['Year', 'Semester'], sort=False):
                
                # Calculate the exact GWA for just this specific semester
                valid = group[group['Is_Included']]
                term_units = valid['Units_Calc'].sum()
                term_weighted = valid['Weighted_Grade'].sum()
                term_gwa_text = f"{term_weighted / term_units:.4f}" if term_units > 0 else "No grades yet"
                
                # Create a clean title for the collapsible box
                expander_title = f"{year} — {sem} | Term GWA: {term_gwa_text}"
                
                # Create the expander
                with st.expander(expander_title):
                    # We only show the relevant columns so it fits nicely
                    display_cols = ['Course', 'Grade', 'Units']

                    # Highlight the rows that are not counted in the GWA
                    not_counted = ~group['Is_Included']
                    term_table = group[display_cols].style.apply(
                        lambda row: ['background-color: rgba(255, 165, 0, 0.25)' if not_counted[row.name] else ''] * len(row),
                        axis=1
                    )
                    
                    # Display the dataframe inside the expander
                    st.dataframe(
                        term_table, 
                        hide_index=True, 
                        width='stretch'
                    )

            st.divider()
            st.subheader("❓ What-if GWA", anchor="what-if-gwa")
            st.markdown("Add courses you want, with their units and its respective grade. This does not change your actual GWA above.")

            added = st.data_editor(
                pd.DataFrame({
                    'Course': pd.Series(dtype='str'),
                    'Units': pd.Series(dtype='float'),
                    'Grade': pd.Series(dtype='str'),
                }),
                num_rows="dynamic",
                hide_index=True,
                width='stretch',
                column_config={
                    'Course': st.column_config.TextColumn("Course code"),
                    'Units': st.column_config.NumberColumn("Units", min_value=1, max_value=12, step=1),
                    'Grade': st.column_config.SelectboxColumn(
                        "Expected grade",
                        options=["1.00", "1.25", "1.50", "1.75", "2.00", "2.25", "2.50", "2.75", "3.00", "4.00", "5.00"]
                    ),
                },
                key=f"what_if_{uploaded_file.name}"
            )

            projected, counted, skipped = what_if_gwa(processed_df, added)
            if skipped:
                st.caption("PE and NSTP courses are not counted in the GWA.")
            if counted:
                col_a, col_b = st.columns(2)
                with col_a:
                    st.metric(
                        label="What-if GWA",
                        value=f"{projected:.4f}",
                        delta=None if pd.isna(overall_gwa) else f"{projected - overall_gwa:+.4f}",
                        delta_color="inverse"  # a lower GWA is better
                    )
                with col_b:
                    st.metric(label="What-if status", value=honor_status(projected))
            else:
                st.caption("Fill in the units and expected grade of a course to see the result.")

    except Exception as e:

        st.error(f"An error occurred: {e}")
