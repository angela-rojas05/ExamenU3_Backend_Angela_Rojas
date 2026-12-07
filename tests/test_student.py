"""Casos adicionales para las reglas financieras, de acceso e idempotencia."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.store import store

from .conftest import graphql


def test_first_day_transaction_belongs_to_the_day_not_opening_balance(
    client: TestClient,
) -> None:
    query = """
    query($account: ID!, $start: Date!, $end: Date!) {
      accountFinancialSeries(accountId: $account, fromDate: $start, toDate: $end) {
        openingBalance
        closingBalance
        points { date totalIncome totalExpense net balance }
      }
    }
    """
    payload = graphql(
        client,
        "admin-empresa-a",
        query,
        {"account": "account-a-bank", "start": "2026-10-31", "end": "2026-10-31"},
    )

    assert "errors" not in payload
    series = payload["data"]["accountFinancialSeries"]
    assert series["openingBalance"] == "1000.00"
    assert series["closingBalance"] == "1200.00"
    assert series["points"] == [
        {
            "date": "2026-10-31",
            "totalIncome": "200.00",
            "totalExpense": "0.00",
            "net": "200.00",
            "balance": "1200.00",
        }
    ]


def test_foreign_company_cannot_create_a_transaction(client: TestClient) -> None:
    mutation = """
    mutation($input: CreateTransactionInput!) {
      createTransaction(input: $input) { id }
    }
    """
    original_count = len(store.transactions)
    payload = graphql(
        client,
        "admin-empresa-a",
        mutation,
        {
            "input": {
                "accountId": "account-b-private",
                "transactionDate": "2026-11-07",
                "transactionType": "EXPENSE",
                "amount": "15.00",
                "idempotencyKey": "foreign-attempt",
            }
        },
    )

    assert payload["data"] is None
    assert payload["errors"][0]["message"] == "Cuenta no disponible"
    assert len(store.transactions) == original_count


def test_normalized_retry_reuses_id_but_a_new_key_creates_another_movement(
    client: TestClient,
) -> None:
    mutation = """
    mutation($input: CreateTransactionInput!) {
      createTransaction(input: $input) { id }
    }
    """
    original_count = len(store.transactions)
    input_data = {
        "accountId": "account-a-bank",
        "transactionDate": "2026-11-06",
        "transactionType": "income",
        "amount": "25.0",
        "idempotencyKey": "normalized-retry",
    }
    first = graphql(client, "admin-empresa-a", mutation, {"input": input_data})
    retry = graphql(
        client,
        "admin-empresa-a",
        mutation,
        {"input": {**input_data, "transactionType": "INCOME", "amount": "25.00"}},
    )
    separate = graphql(
        client,
        "admin-empresa-a",
        mutation,
        {"input": {**input_data, "idempotencyKey": "another-movement"}},
    )

    assert all("errors" not in result for result in (first, retry, separate))
    assert first["data"]["createTransaction"]["id"] == retry["data"]["createTransaction"]["id"]
    assert separate["data"]["createTransaction"]["id"] != first["data"]["createTransaction"]["id"]
    assert len(store.transactions) == original_count + 2
