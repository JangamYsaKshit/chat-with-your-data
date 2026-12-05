
import logging

import pandas as pd
import plotly.express as px

logger = logging.getLogger(__name__)


# Supported chart types
SUPPORTED_CHARTS = {
    "bar",
    "line",
    "pie",
    "scatter",
}


def prepare_visualization(query_result, user_question):
    """
    Prepare a Plotly visualization from SQL query results.

    Args:
        query_result (dict): Formatted SQL query result.
        user_question (str): Original question asked by the user.

    Returns:
        dict: Visualization configuration and Plotly figure.
    """

    if not isinstance(query_result, dict):
        return None

    if not query_result.get("success"):
        return None

    columns = query_result.get("columns", [])
    rows = query_result.get("rows", [])

    if not columns or not rows:
        return None

    try:
        dataframe = pd.DataFrame(rows, columns=columns)

        if dataframe.empty:
            return None

        question = user_question.lower()

        numeric_columns = dataframe.select_dtypes(
            include="number"
        ).columns.tolist()

        if not numeric_columns:
            return None

        # Identify likely chart columns
        date_columns = [
            column for column in dataframe.columns
            if any(word in column.lower() for word in [
                "date", "month", "year", "day"
            ])
        ]

        category_columns = [
            column for column in dataframe.columns
            if column not in numeric_columns
            and column not in date_columns
        ]

        # 1. Pie chart
        if any(word in question for word in [
            "distribution", "percentage", "proportion", "share"
        ]):
            if category_columns:
                category = category_columns[0]
                value = numeric_columns[0]

                figure = px.pie(
                    dataframe,
                    names=category,
                    values=value,
                    title=f"{value} Distribution by {category}"
                )

                return {
                    "chart_type": "pie",
                    "figure": figure
                }

        # 2. Line chart
        if any(word in question for word in [
            "trend", "over time", "monthly", "daily",
            "weekly", "yearly"
        ]):
            if date_columns:
                x_column = date_columns[0]
                y_column = numeric_columns[0]

                figure = px.line(
                    dataframe,
                    x=x_column,
                    y=y_column,
                    markers=True,
                    title=f"{y_column} Trend"
                )

                return {
                    "chart_type": "line",
                    "figure": figure
                }

        # 3. Scatter chart
        if any(word in question for word in [
            "relationship", "correlation", "against"
        ]):
            if len(numeric_columns) >= 2:
                figure = px.scatter(
                    dataframe,
                    x=numeric_columns[0],
                    y=numeric_columns[1],
                    title="Relationship Between Variables"
                )

                return {
                    "chart_type": "scatter",
                    "figure": figure
                }

        # 4. Bar chart
        if category_columns:
            category = category_columns[0]
            value = numeric_columns[0]

            figure = px.bar(
                dataframe,
                x=category,
                y=value,
                title=f"{value} by {category}"
            )

            return {
                "chart_type": "bar",
                "figure": figure
            }

        return None

    except Exception:
        logger.exception("Failed to prepare visualization.")
        return None
