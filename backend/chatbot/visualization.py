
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


def _detect_chart_type(question):
    """
    Detect an explicitly requested chart type.

    Explicit chart names take priority over words such as
    percentage, distribution, proportion, and share.
    """

    question = str(question or "").lower()

    # Check explicit chart types first.
    if re.search(r"\b(pie|donut|doughnut)\s*(chart|graph|plot)?\b", question):
        return "pie"

    if re.search(r"\b(bar)\s*(chart|graph|plot)?\b", question):
        return "bar"

    if re.search(r"\b(line)\s*(chart|graph|plot)?\b", question):
        return "line"

    if re.search(r"\b(scatter)\s*(chart|graph|plot)?\b", question):
        return "scatter"

    # Infer a pie chart when the user asks for a distribution
    # but does not explicitly name another chart type.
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

    # Infer chart types from common analytical language.
    if any(
        phrase in question
        for phrase in [
            "over time",
            "monthly trend",
            "daily trend",
            "weekly trend",
            "yearly trend",
            "sales trend"
        ]
    ):
        return "line"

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


def _create_pie_chart(dataframe, category_columns, numeric_columns):
    """
    Create a pie chart using one category column and one numeric column.

    A category column is required so that each slice represents
    a meaningful category, such as a product category.
    """

    if not category_columns or not numeric_columns:
        logger.warning(
            "Pie chart skipped: a category column and numeric column are required."
        )
        return None

    category = category_columns[0]
    value = numeric_columns[0]

    pie_dataframe = dataframe[[category, value]].copy()

    # Remove rows that cannot contribute to the chart.
    pie_dataframe = pie_dataframe.dropna(
        subset=[category, value]
    )

    # Negative values cannot represent meaningful pie slices.
    pie_dataframe = pie_dataframe[
        pie_dataframe[value] >= 0
    ]

    if pie_dataframe.empty:
        logger.warning(
            "Pie chart skipped: no valid category/value rows."
        )
        return None

    # Combine repeated categories so each category has one slice.
    pie_dataframe = (
        pie_dataframe
        .groupby(category, as_index=False)[value]
        .sum()
    )

    # A pie chart needs at least one positive value.
    if pie_dataframe[value].sum() <= 0:
        logger.warning(
            "Pie chart skipped: total value must be greater than zero."
        )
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


def _create_bar_chart(dataframe, category_columns, numeric_columns):
    """
    Create a category-based bar chart or a numeric summary bar chart.
    """

    if category_columns and numeric_columns:

        category = category_columns[0]
        value = numeric_columns[0]

        figure = px.bar(
            dataframe,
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

    # Single numeric column with multiple rows.
    if len(numeric_columns) == 1 and len(dataframe) > 1:

        value = numeric_columns[0]

        chart_dataframe = dataframe[[value]].copy()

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


def _create_line_chart(dataframe, date_columns, category_columns, numeric_columns):
    """
    Create a line chart using a date column and a numeric column.
    """

    if not numeric_columns:
        return None

    if date_columns:
        x_column = date_columns[0]

    elif category_columns:
        x_column = category_columns[0]

    else:
        logger.warning(
            "Line chart skipped: no suitable x-axis column found."
        )
        return None

    y_column = numeric_columns[0]

    figure = px.line(
        dataframe,
        x=x_column,
        y=y_column,
        markers=True,
        title=f"{y_column} Trend"
    )

    figure.update_layout(
        xaxis_title=str(x_column),
        yaxis_title=str(y_column),
        template="plotly_white"
    )

    return {
        "chart_type": "line",
        "figure": figure
    }


def _create_scatter_chart(dataframe, numeric_columns):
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

    figure = px.scatter(
        dataframe,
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


def prepare_visualization(query_result, user_question):
    """
    Prepare a Plotly visualization from SQL query results.

    Supported charts:
    - Category-based bar charts
    - Single-numeric-column bar charts
    - One-row numeric summary bar charts
    - Pie charts
    - Line charts
    - Scatter charts

    Explicit chart requests are handled before automatic chart selection.

    Query result rows are expected to be a list of dictionaries.
    """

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

        # Build the DataFrame from SQL result rows.
        dataframe = pd.DataFrame(rows)

        # Preserve the SQL result column order.
        dataframe = dataframe.reindex(columns=columns)

        if dataframe.empty:
            return None

        question = str(user_question or "").lower()

        # Convert numeric-looking columns, including Decimal values.
        for column in dataframe.columns:

            converted = pd.to_numeric(
                dataframe[column],
                errors="coerce"
            )

            if converted.notna().any():
                dataframe[column] = converted

        numeric_columns = dataframe.select_dtypes(
            include="number"
        ).columns.tolist()

        if not numeric_columns:
            logger.info(
                "Visualization skipped: no numeric columns found."
            )
            return None

        # Identify date-like columns.
        date_columns = [
            column
            for column in dataframe.columns
            if any(
                word in str(column).lower()
                for word in ["date", "month", "year", "day"]
            )
        ]

        # Convert date-like columns.
        for column in date_columns:

            parsed_dates = pd.to_datetime(
                dataframe[column],
                errors="coerce"
            )

            if parsed_dates.notna().any():
                dataframe[column] = parsed_dates

        # Identify categorical columns.
        category_columns = [
            column
            for column in dataframe.columns
            if column not in numeric_columns
            and column not in date_columns
        ]

        # ---------------------------------------------------------
        # 1. Detect the requested chart type.
        # ---------------------------------------------------------

        requested_chart = _detect_chart_type(question)

        logger.info(
            "Requested chart type: %s",
            requested_chart or "automatic"
        )

        # ---------------------------------------------------------
        # 2. Handle explicit chart requests first.
        # ---------------------------------------------------------

        if requested_chart == "pie":

            return _create_pie_chart(
                dataframe,
                category_columns,
                numeric_columns
            )

        if requested_chart == "bar":

            return _create_bar_chart(
                dataframe,
                category_columns,
                numeric_columns
            )

        if requested_chart == "line":

            return _create_line_chart(
                dataframe,
                date_columns,
                category_columns,
                numeric_columns
            )

        if requested_chart == "scatter":

            return _create_scatter_chart(
                dataframe,
                numeric_columns
            )

        # ---------------------------------------------------------
        # 3. Automatic chart selection.
        # ---------------------------------------------------------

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
