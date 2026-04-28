---
name: calculator
title: Basic Calculator
language: python
---

# Basic Calculator

Implement a simple calculator module that performs arithmetic operations on two numbers.

## Requirements

- MUST support addition of two integers or floats
- MUST support subtraction of two integers or floats
- MUST support multiplication of two integers or floats
- MUST support division of two integers or floats
- MUST raise a ValueError with message "Division by zero" when dividing by zero
- SHOULD handle negative numbers correctly in all operations

## Constraints

- Use only Python standard library — no external packages
- All functions must accept int or float arguments
- Module must expose four functions: add, subtract, multiply, divide

## Test Scenarios

- name: test_add_two_integers
  input: add(2, 3)
  expected: 5

- name: test_add_floats
  input: add(1.5, 2.5)
  expected: 4.0

- name: test_subtract_positive
  input: subtract(10, 4)
  expected: 6

- name: test_multiply_negatives
  input: multiply(-3, 4)
  expected: -12

- name: test_divide_normal
  input: divide(10, 2)
  expected: 5.0

- name: test_divide_by_zero_raises
  input: divide(10, 0)
  expected: raises ValueError

## Edge Cases

- name: test_add_zeros
  input: add(0, 0)
  expected: 0
  rationale: identity element — zero plus zero must equal zero, not None or error

- name: test_add_negative_and_positive
  input: add(-5, 5)
  expected: 0
  rationale: cancellation — result is zero, not a small float

- name: test_divide_negative_numerator
  input: divide(-10, 2)
  expected: -5.0
  rationale: sign preservation in division

- name: test_multiply_by_zero
  input: multiply(99999, 0)
  expected: 0
  rationale: anything times zero must be exactly zero

- name: test_divide_result_is_float
  input: divide(1, 3)
  expected: 0.3333333333333333
  rationale: integer 1 divided by 3 must return a float, not truncate to 0
