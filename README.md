# UPMin CSRS Grades Visualizer and GWA Calculator

A web app for UPMin students that computes your GWA from your saved CSRS grades page, so you don't have to type each grade into a GWA calculator.

**Live app:** https://csrsgradesvisualizer.streamlit.app/

## How to use

1. Log in to the UPMin CSRS portal and open the **Grades** page.
2. Press `Ctrl + S`, or `Cmd + S` on a Mac, and save the page as an HTML file.
3. Open the [live app](https://csrsgradesvisualizer.streamlit.app/) and upload the saved file.

![How to save the CSRS grades page and upload it to the app](assets/tutorial.gif)

## What you get

- Cumulative GWA and total academic units
- Honor standing based on your GWA
- A chart of your GWA per term
- A summary table per term and your full grade history
- A what-if section where you add expected courses and grades to see how your GWA would change

## How the GWA is computed

The GWA is the sum of each grade multiplied by its units, divided by the total units.

- PE and NSTP courses are not counted.
- Only numeric grades are counted, so entries such as INC and DRP are left out.
- The Removal column is not used. Each course is counted using the Grade column only.
- Honor standing is based on GWA alone and does not check other requirements for honors.

Please treat the result as an estimate and confirm your official GWA and honor standing with the university.

## Your data

The app's code does not save your file or collect your information. Your file is read in memory on Streamlit's servers, and it is cleared when you remove it or close the tab. Streamlit, which hosts the app, may keep its own visitor statistics.

## Run it locally

```
pip install -r requirements.txt
streamlit run app.py
```

## Built with

Python, Streamlit, pandas, Altair and BeautifulSoup
