import logging
import re

import pandas as pd
import plotly.express as px


logger = logging.getLogger(__name__)


SUPPORTED_CHARTS = {
    "bar",
    "line",
    "pie",
    "scatter"
}


# =========================================================
# 1. CHART TYPE DETECTION
# =========================================================

def _detect_chart_type(question):
    """
    Detect the chart type requested by the user.

    Explicit chart names take priority over automatically
    inferred chart types.
    """

    question = str(question or "").lower()

    # Explicit chart requests.
    if re.search(r"\b(pie|donut|doughnut)\s*(chart|graph|plot)?\b", question):
        return "pie"

    if re.search(r"\bbar\s*(chart|graph|plot)?\b", question):
        return "bar"

    if re.search(r"\bline\s*(chart|graph|plot)?\b", question):
        return "line"

    if re.search(r"\bscatter\s*(chart|graph|plot)?\b", question):
        return "scatter"

    # Infer line charts from time-related analytical requests.
    line_patterns = [
        r"\bover time\b",
        r"\bmonthly trend\b",
        r"\bdaily trend\b",
        r"\bweekly trend\b",
        r"\byearly trend\b",
        r"\bquarterly trend\b",
        r"\bsales trend\b",
        r"\brevenue trend\b",
        r"\btrend over\b",
        r"\btime series\b",
        r"\bby month\b",
        r"\bby year\b",
        r"\bby day\b",
        r"\bby week\b"
    ]

    if any(re.search(pattern, question) for pattern in line_patterns):
        return "line"

    # Infer pie charts from distribution-related requests.
    if any(
        re.search(rf"\b{word}\b", question)
        for word in [
            "distribution",
            "percentage",
            "proportion",
            "share"
        ]
    ):
        return "pie"

    # Infer scatter charts from relationship-related requests.
    if any(
        phrase in question
        for phrase in [
            "correlation",
            "relationship between",
            "relationship of"
        ]
    ):
        return "scatter"

    return None


# =========================================================
# 2. DATA PREPARATION HELPERS
# =========================================================

def _is_date_column_name(column_name):
    """
    Identify columns whose names suggest date or time information.
    """

    name = str(column_name).strip().lower()

    date_patterns = [
        r"\bdate\b",
        r"\bdatetime\b",
        r"\btimestamp\b",
        r"\btime\b",
        r"\bmonth\b",
        r"\byear\b",
        r"\bday\b",
        r"\bweek\b",
        r"\bquarter\b",
        r"\bperiod\b"
    ]

    return any(
        re.search(pattern, name)
        for pattern in date_patterns
    )


def _parse_date_column(series, column_name):
    """
    Convert a date-related column into a suitable datetime series.

    Special handling is provided for numeric years so values
    such as 2023 do not become nanosecond timestamps.
    """

    clean_series = series.copy()

    # Handle numeric year values such as 2023, 2024, 2025.
    if re.search(r"\byear\b", str(column_name).lower()):

        numeric_values = pd.to_numeric(
            clean_series,
            errors="coerce"
        )

        valid_years = numeric_values.dropna()

        if (
            not valid_years.empty
            and valid_years.between(1000, 9999).all()
        ):

            return pd.to_datetime(
                numeric_values.astype("Int64").astype("string"),
                format="%Y",
                errors="coerce"
            )

    # Handle normal date and datetime strings.
    parsed_dates = pd.to_datetime(
        clean_series,
        errors="coerce"
    )

    return parsed_dates


def _prepare_dataframe(query_result):
    """
    Convert SQL query results into a clean DataFrame.

    Returns:
        dataframe
        date_columns
        numeric_columns
        category_columns
    """

    columns = query_result.get("columns", [])
    rows = query_result.get("rows", [])

    dataframe = pd.DataFrame(rows)

    dataframe = dataframe.reindex(
        columns=columns
    )

    if dataframe.empty:
        return None, [], [], []

    date_columns = []

    # Identify date-related columns before numeric detection.
    for column in dataframe.columns:

        if _is_date_column_name(column):

            parsed_dates = _parse_date_column(
                dataframe[column],
                column
            )

            if parsed_dates.notna().any():

                dataframe[column] = parsed_dates
                date_columns.append(column)

    # Convert numeric-looking columns.
    for column in dataframe.columns:

        if column in date_columns:
            continue

        converted = pd.to_numeric(
            dataframe[column],
            errors="coerce"
        )

        if converted.notna().any():
            dataframe[column] = converted

    numeric_columns = [
        column
        for column in dataframe.columns
        if (
            pd.api.types.is_numeric_dtype(dataframe[column])
            and column not in date_columns
        )
    ]

    category_columns = [
        column
        for column in dataframe.columns
        if (
            column not in numeric_columns
            and column not in date_columns
        )
    ]

    return (
        dataframe,
        date_columns,
        numeric_columns,
        category_columns
    )


# =========================================================
# 3. PIE CHART
# =========================================================

def _create_pie_chart(
    dataframe,
    category_columns,
    numeric_columns
):
    """
    Create a pie chart using one category column
    and one numeric column.
    """

    if not category_columns or not numeric_columns:

        logger.warning(
            "Pie chart skipped: a category and numeric column are required."
        )

        return None

    category = category_columns[0]
    value = numeric_columns[0]

    pie_dataframe = dataframe[
        [category, value]
    ].copy()

    pie_dataframe = pie_dataframe.dropna(
        subset=[category, value]
    )

    # Negative values cannot represent pie slices.
    pie_dataframe = pie_dataframe[
        pie_dataframe[value] >= 0
    ]

    if pie_dataframe.empty:
        return None

    # Combine repeated categories.
    pie_dataframe = (
        pie_dataframe
        .groupby(category, as_index=False)[value]
        .sum()
    )

    if pie_dataframe[value].sum() <= 0:
        return None

    figure = px.pie(
        pie_dataframe,
        names=category,
        values=value,
        title=f"{value} Distribution by {category}",
        hole=0
    )

    figure.update_traces(
        textposition="inside",
        textinfo="label+percent",
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Value: %{value:,.2f}<br>"
            "Share: %{percent}"
            "<extra></extra>"
        )
    )

    figure.update_layout(
        template="plotly_white",
        showlegend=True
    )

    return {
        "chart_type": "pie",
        "figure": figure
    }


# =========================================================
# 4. BAR CHART
# =========================================================

def _create_bar_chart(
    dataframe,
    category_columns,
    numeric_columns
):
    """
    Create a category-based or numeric summary bar chart.
    """

    # Category + numeric measure.
    if category_columns and numeric_columns:

        category = category_columns[0]
        value = numeric_columns[0]

        chart_dataframe = dataframe[
            [category, value]
        ].dropna(
            subset=[category, value]
        )

        if chart_dataframe.empty:
            return None

        figure = px.bar(
            chart_dataframe,
            x=category,
            y=value,
            title=f"{value} by {category}",
            text_auto=True
        )

        figure.update_layout(
            xaxis_title=str(category),
            yaxis_title=str(value),
            template="plotly_white",
            showlegend=False
        )

        return {
            "chart_type": "bar",
            "figure": figure
        }

    # One-row numeric summary.
    if len(dataframe) == 1 and len(numeric_columns) >= 2:

        summary_dataframe = pd.DataFrame({
            "Metric": numeric_columns,
            "Value": [
                dataframe.iloc[0][column]
                for column in numeric_columns
            ]
        })

        summary_dataframe["Metric"] = (
            summary_dataframe["Metric"]
            .str.replace("_", " ", regex=False)
            .str.replace(
                r"\b\w",
                lambda match: match.group().upper(),
                regex=True
            )
        )

        figure = px.bar(
            summary_dataframe,
            x="Metric",
            y="Value",
            title="Numeric Summary",
            text="Value"
        )

        figure.update_traces(
            texttemplate="%{text:,.2f}",
            textposition="outside",
            cliponaxis=False
        )

        figure.update_layout(
            xaxis_title="Metric",
            yaxis_title="Value",
            template="plotly_white",
            showlegend=False,
            uniformtext_minsize=8,
            uniformtext_mode="hide"
        )

        return {
            "chart_type": "bar",
            "figure": figure
        }

    # One numeric column with multiple rows.
    if len(numeric_columns) == 1 and len(dataframe) > 1:

        value = numeric_columns[0]

        chart_dataframe = dataframe[
            [value]
        ].dropna().copy()

        chart_dataframe.insert(
            0,
            "Rank",
            range(1, len(chart_dataframe) + 1)
        )

        figure = px.bar(
            chart_dataframe,
            x="Rank",
            y=value,
            title=f"{value} by Rank",
            text=value
        )

        figure.update_traces(
            texttemplate="%{text:,.2f}",
            textposition="outside",
            cliponaxis=False
        )

        figure.update_layout(
            xaxis_title="Rank",
            yaxis_title=str(value),
            template="plotly_white",
            showlegend=False
        )

        return {
            "chart_type": "bar",
            "figure": figure
        }

    return None


# =========================================================
# 5. LINE CHART
# =========================================================

def _create_line_chart(
    dataframe,
    date_columns,
    category_columns,
    numeric_columns
):
    """
    Create a line chart using a date, time, or category column.

    Date columns are preferred for time-series visualizations.
    A category column is used when no date column is available.
    """

    if not numeric_columns:

        logger.warning(
            "Line chart skipped: no numeric measure found."
        )

        return None

    # Select the X-axis.
    if date_columns:

        x_column = date_columns[0]

    elif category_columns:

        x_column = category_columns[0]

    else:

        logger.warning(
            "Line chart skipped: no suitable X-axis column found."
        )

        return None

    # Select the Y-axis.
    y_column = numeric_columns[0]

    chart_dataframe = dataframe[
        [x_column, y_column]
    ].copy()

    # Remove rows with missing X or Y values.
    chart_dataframe = chart_dataframe.dropna(
        subset=[x_column, y_column]
    )

    if chart_dataframe.empty:
        return None

    # Sort date-based data chronologically.
    if x_column in date_columns:

        chart_dataframe = chart_dataframe.sort_values(
            by=x_column
        )

    # Convert the Y-axis to numeric.
    chart_dataframe[y_column] = pd.to_numeric(
        chart_dataframe[y_column],
        errors="coerce"
    )

    chart_dataframe = chart_dataframe.dropna(
        subset=[y_column]
    )

    if chart_dataframe.empty:
        return None

    figure = px.line(
        chart_dataframe,
        x=x_column,
        y=y_column,
        markers=True,
        title=f"{y_column} Trend"
    )

    figure.update_layout(
        xaxis_title=str(x_column),
        yaxis_title=str(y_column),
        template="plotly_white",
        hovermode="x unified"
    )

    if x_column in date_columns:
        figure.update_xaxes(
            type="date"
        )

    return {
        "chart_type": "line",
        "figure": figure
    }


# =========================================================
# 6. SCATTER CHART
# =========================================================

def _create_scatter_chart(
    dataframe,
    numeric_columns
):
    """
    Create a scatter chart using two numeric columns.
    """

    if len(numeric_columns) < 2:

        logger.warning(
            "Scatter chart skipped: at least two numeric columns are required."
        )

        return None

    x_column = numeric_columns[0]
    y_column = numeric_columns[1]

    chart_dataframe = dataframe[
        [x_column, y_column]
    ].dropna()

    if chart_dataframe.empty:
        return None

    figure = px.scatter(
        chart_dataframe,
        x=x_column,
        y=y_column,
        title=f"{y_column} vs {x_column}"
    )

    figure.update_layout(
        xaxis_title=str(x_column),
        yaxis_title=str(y_column),
        template="plotly_white"
    )

    return {
        "chart_type": "scatter",
        "figure": figure
    }


# =========================================================
# 7. MAIN VISUALIZATION FUNCTION
# =========================================================

def prepare_visualization(
    query_result,
    user_question
):
    """
    Prepare a Plotly visualization from SQL query results.

    Supported charts:
    - Bar
    - Line
    - Pie
    - Scatter

    Explicit chart requests are handled before automatic
    chart selection.

    Returns:
        {
            "chart_type": chart type,
            "figure": Plotly figure
        }

    Returns None when a suitable visualization cannot
    be created.
    """

    # -----------------------------------------------------
    # Validate query result.
    # -----------------------------------------------------

    if not isinstance(query_result, dict):

        logger.warning(
            "Visualization skipped: query result is not a dictionary."
        )

        return None

    if query_result.get("success") is not True:

        logger.warning(
            "Visualization skipped: query was not successful."
        )

        return None

    columns = query_result.get("columns", [])
    rows = query_result.get("rows", [])

    if not isinstance(columns, list) or not columns:

        logger.warning(
            "Visualization skipped: no columns returned."
        )

        return None

    if not isinstance(rows, list) or not rows:

        logger.warning(
            "Visualization skipped: no rows returned."
        )

        return None

    try:

        # -------------------------------------------------
        # Prepare DataFrame.
        # -------------------------------------------------

        (
            dataframe,
            date_columns,
            numeric_columns,
            category_columns
        ) = _prepare_dataframe(query_result)

        if dataframe is None or dataframe.empty:
            return None

        logger.info(
            "Visualization data prepared: rows=%s, columns=%s, "
            "dates=%s, numeric=%s, categories=%s",
            len(dataframe),
            len(dataframe.columns),
            date_columns,
            numeric_columns,
            category_columns
        )

        # -------------------------------------------------
        # Detect requested chart type.
        # -------------------------------------------------

        requested_chart = _detect_chart_type(
            user_question
        )

        logger.info(
            "Requested chart type: %s",
            requested_chart or "automatic"
        )

        # -------------------------------------------------
        # Handle explicit chart requests.
        # -------------------------------------------------

        if requested_chart == "line":

            return _create_line_chart(
                dataframe,
                date_columns,
                category_columns,
                numeric_columns
            )

        if requested_chart == "bar":

            return _create_bar_chart(
                dataframe,
                category_columns,
                numeric_columns
            )

        if requested_chart == "pie":

            return _create_pie_chart(
                dataframe,
                category_columns,
                numeric_columns
            )

        if requested_chart == "scatter":

            return _create_scatter_chart(
                dataframe,
                numeric_columns
            )

        # -------------------------------------------------
        # Automatic chart selection.
        # -------------------------------------------------

        # Date-based data is suitable for a line chart.
        if date_columns:

            return _create_line_chart(
                dataframe,
                date_columns,
                category_columns,
                numeric_columns
            )

        # Category + numeric data is suitable for a bar chart.
        if category_columns:

            return _create_bar_chart(
                dataframe,
                category_columns,
                numeric_columns
            )

        # One-row numeric summaries.
        if len(dataframe) == 1 and len(numeric_columns) >= 2:

            return _create_bar_chart(
                dataframe,
                category_columns,
                numeric_columns
            )

        # Single numeric column with multiple rows.
        if len(numeric_columns) == 1 and len(dataframe) > 1:

            return _create_bar_chart(
                dataframe,
                category_columns,
                numeric_columns
            )

        logger.info(
            "No suitable visualization could be prepared."
        )

        return None

    except Exception:

        logger.exception(
            "Failed to prepare visualization."
        )

        return None
