"""Smoke tests for the django-calendar package."""

import django_calendar


def test_package_imports() -> None:
    assert django_calendar.__version__
