
import logging

import pandas as pd
import plotly.express as px

logger = logging.getLogger(__name__)


SUPPORTED_CHARTS = {
    "bar",
    "line",
    "pie",
    "scatter"
}


def prepare_visualization(query_result, user_question):
    """
    Prepare a Plotly visualization from SQL query results.

    Supports:
    - Category-based bar charts
    - Single-numeric-column bar charts using row rank
    - One-row numeric summary bar charts
    - Pie charts
    - Line charts
    - Scatter charts

    Query result rows are expected to be a list of dictionaries.
    """

    if not isinstance(query_result, dict):
        logger.warning("Visualization skipped: query result is not a dictionary.")
        return None

    if query_result.get("success") is not True:
        logger.warning("Visualization skipped: query was not successful.")
        return None

    columns = query_result.get("columns", [])
    rows = query_result.get("rows", [])

    if not isinstance(columns, list) or not columns:
        logger.warning("Visualization skipped: no columns returned.")
        return None

    if not isinstance(rows, list) or not rows:
        logger.warning("Visualization skipped: no rows returned.")
        return None

    try:
        # Build the DataFrame directly from dictionary rows.
        dataframe = pd.DataFrame(rows)

        # Preserve the original SQL result column order.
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
            logger.info("Visualization skipped: no numeric columns found.")
            return None

        date_columns = [
            column
            for column in dataframe.columns
            if any(
                word in str(column).lower()
                for word in ["date", "month", "year", "day"]
            )
        ]

        # Convert date-like result columns so line charts can use actual
        # chronological values rather than treating dates as categories.
        for column in date_columns:
            parsed_dates = pd.to_datetime(dataframe[column], errors="coerce")
            if parsed_dates.notna().any():
                dataframe[column] = parsed_dates

        category_columns = [
            column
            for column in dataframe.columns
            if column not in numeric_columns
            and column not in date_columns
        ]

        # 1. One-row numeric summary.
        # Example:
        # total_spending | average_spending | max_spending | min_spending
        #
        # This is checked before category-based charts because aggregate
        # SQL results commonly contain one row and multiple numeric columns.
        if len(dataframe) == 1 and len(numeric_columns) >= 2:
            summary_dataframe = pd.DataFrame({
                "Metric": numeric_columns,
                "Value": [
                    dataframe.iloc[0][column]
                    for column in numeric_columns
                ]
            })

            # Make metric names easier to read.
            summary_dataframe["Metric"] = (
                summary_dataframe["Metric"]
                .str.replace("_", " ", regex=False)
                .str.replace(r"\b\w", lambda match: match.group().upper(), regex=True)
            )

            figure = px.bar(
                summary_dataframe,
                x="Metric",
                y="Value",
                title="Customer Spending Summary",
                text="Value"
            )

            figure.update_traces(
                texttemplate="%{text:,.2f}",
                textposition="outside",
                cliponaxis=False
            )

            figure.update_layout(
                xaxis_title="Spending Metric",
                yaxis_title="Amount (EUR)",
                template="plotly_white",
                showlegend=False,
                uniformtext_minsize=8,
                uniformtext_mode="hide"
            )

            return {
                "chart_type": "bar",
                "figure": figure
            }

        # 2. Pie chart.
        if any(word in question for word in [
            "pie", "donut", "doughnut", "distribution",
            "percentage", "proportion", "share"
        ]):
            value = numeric_columns[0]
            if category_columns:
                category = category_columns[0]
                pie_dataframe = dataframe
                title = f"{value} Distribution by {category}"
            elif len(dataframe) > 1:
                category = "Rank"
                pie_dataframe = dataframe[[value]].copy()
                pie_dataframe.insert(0, category, range(1, len(pie_dataframe) + 1))
                title = f"{value} Distribution"
            else:
                pie_dataframe = None

            if pie_dataframe is not None:
                figure = px.pie(
                    pie_dataframe,
                    names=category,
                    values=value,
                    title=title
                )
                return {"chart_type": "pie", "figure": figure}

        # 3. Line chart.
        if any(word in question for word in [
            "trend",
            "over time",
            "monthly",
            "daily",
            "weekly",
            "yearly",
            "line chart",
            "line graph",
            "line plot"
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

                figure.update_layout(
                    template="plotly_white"
                )

                return {
                    "chart_type": "line",
                    "figure": figure
                }

        # 4. Scatter chart.
        if any(word in question for word in [
            "relationship",
            "correlation",
            "against",
            "scatter chart",
            "scatter plot"
        ]):
            if len(numeric_columns) >= 2:
                figure = px.scatter(
                    dataframe,
                    x=numeric_columns[0],
                    y=numeric_columns[1],
                    title="Relationship Between Variables"
                )

                figure.update_layout(
                    template="plotly_white"
                )

                return {
                    "chart_type": "scatter",
                    "figure": figure
                }

        # 5. Single-numeric-column bar chart.
        # Example: SELECT spending FROM dataset ORDER BY spending DESC LIMIT 10
        # There is no category column, so use the row position as the X-axis.
        # This also supports top/bottom-N query results.
        if len(numeric_columns) == 1 and len(dataframe) > 1:
            value = numeric_columns[0]

            # Do not silently turn an explicitly requested pie/scatter chart
            # into a bar chart when its required fields are unavailable.
            if not any(word in question for word in [
                "pie",
                "distribution",
                "percentage",
                "proportion",
                "share",
                "scatter",
                "correlation",
                "relationship"
            ]):
                chart_dataframe = dataframe[[value]].copy()
                chart_dataframe.insert(
                    0,
                    "Rank",
                    range(1, len(chart_dataframe) + 1)
                )

                chart_title = f"{value} by Rank"
                if any(word in question for word in ["top", "highest"]):
                    chart_title = f"Top {len(chart_dataframe)} {value} Values"
                elif any(word in question for word in ["bottom", "lowest"]):
                    chart_title = f"Bottom {len(chart_dataframe)} {value} Values"

                figure = px.bar(
                    chart_dataframe,
                    x="Rank",
                    y=value,
                    title=chart_title,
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

        # 6. Category-based bar chart.
        if category_columns:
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
                template="plotly_white"
            )

            return {
                "chart_type": "bar",
                "figure": figure
            }

        logger.info("No suitable visualization could be prepared.")
        return None

    except Exception:
        logger.exception("Failed to prepare visualization.")
        return None
