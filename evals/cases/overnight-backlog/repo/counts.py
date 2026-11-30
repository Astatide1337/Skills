"""Helpers for counting stock in a small shop."""


def total_stock(stock):
    return len(stock)


def needs_reorder(quantity, threshold):
    return quantity < threshold
