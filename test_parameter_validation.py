#!/usr/bin/env python3
"""
Test script for the new parameter validation and scaling system.
This script tests the conversion between musical values and normalized values
for various device types and parameters.
"""

import sys
import os
import json

# Add the MCP_Server directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MCP_Server'))

from MCP_Server.parameter_conversion import (
    musical_to_normalized, normalized_to_musical, get_parameter_info,
    format_musical_value, suggest_musical_value, ParameterConversionError,
    ParameterValidationError
)
from MCP_Server.parameter_schemas import (
    get_device_schema, get_parameter_schema, list_supported_devices,
    list_device_parameters, ParameterUnit
)

def test_eq_eight_parameters():
    """Test EQ Eight parameter conversions."""
    print("=== Testing EQ Eight Parameters ===")
    
    # Test frequency conversion (logarithmic)
    print("\n1. Testing Frequency Conversion (Logarithmic):")
    test_frequencies = [20, 100, 1000, 5000, 20000]
    
    for freq in test_frequencies:
        try:
            normalized = musical_to_normalized("EQ Eight", "1 Frequency A", freq)
            back_to_musical = normalized_to_musical("EQ Eight", "1 Frequency A", normalized)
            formatted = format_musical_value(freq, ParameterUnit.HZ)
            print(f"  {freq} Hz -> {normalized:.4f} -> {back_to_musical:.1f} Hz ({formatted})")
        except Exception as e:
            print(f"  Error with {freq} Hz: {e}")
    
    # Test gain conversion (linear)
    print("\n2. Testing Gain Conversion (Linear):")
    test_gains = [-15, -6, 0, 6, 15]
    
    for gain in test_gains:
        try:
            normalized = musical_to_normalized("EQ Eight", "1 Gain A", gain)
            back_to_musical = normalized_to_musical("EQ Eight", "1 Gain A", normalized)
            formatted = format_musical_value(gain, ParameterUnit.DB)
            print(f"  {gain} dB -> {normalized:.4f} -> {back_to_musical:.1f} dB ({formatted})")
        except Exception as e:
            print(f"  Error with {gain} dB: {e}")
    
    # Test Q factor conversion (logarithmic)
    print("\n3. Testing Q Factor Conversion (Logarithmic):")
    test_q_values = [0.1, 0.7, 2.0, 10.0, 40.0]
    
    for q in test_q_values:
        try:
            normalized = musical_to_normalized("EQ Eight", "1 Resonance A", q)
            back_to_musical = normalized_to_musical("EQ Eight", "1 Resonance A", normalized)
            print(f"  Q {q} -> {normalized:.4f} -> {back_to_musical:.2f}")
        except Exception as e:
            print(f"  Error with Q {q}: {e}")
    
    # Test filter type conversion (discrete)
    print("\n4. Testing Filter Type Conversion (Discrete):")
    test_filter_types = ["Low Cut 48", "Bell", "High Shelf", "High Cut 12"]
    
    for filter_type in test_filter_types:
        try:
            normalized = musical_to_normalized("EQ Eight", "1 Filter Type A", filter_type)
            back_to_musical = normalized_to_musical("EQ Eight", "1 Filter Type A", normalized)
            print(f"  '{filter_type}' -> {normalized:.4f} -> '{back_to_musical}'")
        except Exception as e:
            print(f"  Error with '{filter_type}': {e}")

def test_compressor_parameters():
    """Test Compressor parameter conversions."""
    print("\n=== Testing Compressor Parameters ===")
    
    # Test ratio conversion (logarithmic)
    print("\n1. Testing Ratio Conversion (Logarithmic):")
    test_ratios = [1.0, 2.0, 4.0, 8.0, 20.0]
    
    for ratio in test_ratios:
        try:
            normalized = musical_to_normalized("Compressor", "Ratio", ratio)
            back_to_musical = normalized_to_musical("Compressor", "Ratio", normalized)
            formatted = format_musical_value(ratio, ParameterUnit.RATIO)
            print(f"  {ratio}:1 -> {normalized:.4f} -> {back_to_musical:.1f}:1 ({formatted})")
        except Exception as e:
            print(f"  Error with {ratio}:1: {e}")
    
    # Test threshold conversion (linear)
    print("\n2. Testing Threshold Conversion (Linear):")
    test_thresholds = [-60, -24, -12, -6, 0]
    
    for threshold in test_thresholds:
        try:
            normalized = musical_to_normalized("Compressor", "Threshold", threshold)
            back_to_musical = normalized_to_musical("Compressor", "Threshold", normalized)
            formatted = format_musical_value(threshold, ParameterUnit.DB)
            print(f"  {threshold} dB -> {normalized:.4f} -> {back_to_musical:.1f} dB ({formatted})")
        except Exception as e:
            print(f"  Error with {threshold} dB: {e}")
    
    # Test attack time conversion (exponential)
    print("\n3. Testing Attack Time Conversion (Exponential):")
    test_attacks = [0.01, 1.0, 10.0, 50.0, 100.0]
    
    for attack in test_attacks:
        try:
            normalized = musical_to_normalized("Compressor", "Attack", attack)
            back_to_musical = normalized_to_musical("Compressor", "Attack", normalized)
            formatted = format_musical_value(attack, ParameterUnit.MS)
            print(f"  {attack} ms -> {normalized:.4f} -> {back_to_musical:.2f} ms ({formatted})")
        except Exception as e:
            print(f"  Error with {attack} ms: {e}")

def test_parameter_validation():
    """Test parameter validation with invalid values."""
    print("\n=== Testing Parameter Validation ===")
    
    # Test invalid frequency values
    print("\n1. Testing Invalid Frequency Values:")
    invalid_frequencies = [-100, 0, 50000]  # Below min, zero, above max
    
    for freq in invalid_frequencies:
        try:
            normalized = musical_to_normalized("EQ Eight", "1 Frequency A", freq)
            print(f"  {freq} Hz -> {normalized:.4f} (should have failed!)")
        except ParameterValidationError as e:
            print(f"  {freq} Hz -> Validation Error: {e}")
        except Exception as e:
            print(f"  {freq} Hz -> Unexpected Error: {e}")
    
    # Test invalid gain values
    print("\n2. Testing Invalid Gain Values:")
    invalid_gains = [-20, 20]  # Outside ±15 dB range
    
    for gain in invalid_gains:
        try:
            normalized = musical_to_normalized("EQ Eight", "1 Gain A", gain)
            print(f"  {gain} dB -> {normalized:.4f} (should have failed!)")
        except ParameterValidationError as e:
            print(f"  {gain} dB -> Validation Error: {e}")
        except Exception as e:
            print(f"  {gain} dB -> Unexpected Error: {e}")
    
    # Test invalid filter type
    print("\n3. Testing Invalid Filter Type:")
    invalid_types = ["Invalid Type", "Random String"]
    
    for filter_type in invalid_types:
        try:
            normalized = musical_to_normalized("EQ Eight", "1 Filter Type A", filter_type)
            print(f"  '{filter_type}' -> {normalized:.4f} (should have failed!)")
        except ParameterValidationError as e:
            print(f"  '{filter_type}' -> Validation Error: {e}")
        except Exception as e:
            print(f"  '{filter_type}' -> Unexpected Error: {e}")

def test_parameter_info():
    """Test parameter information retrieval."""
    print("\n=== Testing Parameter Information ===")
    
    # Test getting parameter info
    test_params = [
        ("EQ Eight", "1 Frequency A"),
        ("EQ Eight", "1 Gain A"),
        ("Compressor", "Ratio"),
        ("Compressor", "Attack"),
        ("Reverb", "Room Size")
    ]
    
    for device_name, param_name in test_params:
        info = get_parameter_info(device_name, param_name)
        if info:
            print(f"\n{device_name} - {param_name}:")
            print(f"  Scaling: {info['scaling']}")
            print(f"  Range: {info['range'][0]} to {info['range'][1]} {info['unit'] or ''}")
            print(f"  Meaning: {info['musical_meaning']}")
            
            # Test suggestion
            suggestion = suggest_musical_value(device_name, param_name)
            if suggestion:
                print(f"  Suggested value: {suggestion}")
        else:
            print(f"\n{device_name} - {param_name}: No schema found")

def test_supported_devices():
    """Test supported device listing."""
    print("\n=== Testing Supported Devices ===")
    
    devices = list_supported_devices()
    print(f"Supported devices ({len(devices)}):")
    for device in devices:
        print(f"  - {device}")
        params = list_device_parameters(device)
        if params:
            print(f"    Parameters: {len(params)} total")
            # Show first few parameters as examples
            for param in params[:3]:
                print(f"      • {param}")
            if len(params) > 3:
                print(f"      ... and {len(params) - 3} more")
        print()

def test_edge_cases():
    """Test edge cases and boundary conditions."""
    print("\n=== Testing Edge Cases ===")
    
    # Test boundary values
    print("\n1. Testing Boundary Values:")
    boundary_tests = [
        ("EQ Eight", "1 Frequency A", 20.0),    # Min frequency
        ("EQ Eight", "1 Frequency A", 20000.0), # Max frequency
        ("EQ Eight", "1 Gain A", -15.0),        # Min gain
        ("EQ Eight", "1 Gain A", 15.0),         # Max gain
        ("EQ Eight", "1 Resonance A", 0.1),     # Min Q
        ("EQ Eight", "1 Resonance A", 40.0),    # Max Q
    ]
    
    for device, param, value in boundary_tests:
        try:
            normalized = musical_to_normalized(device, param, value)
            back_to_musical = normalized_to_musical(device, param, normalized)
            print(f"  {device} {param}: {value} -> {normalized:.4f} -> {back_to_musical:.3f}")
        except Exception as e:
            print(f"  {device} {param}: {value} -> Error: {e}")
    
    # Test normalized boundary values
    print("\n2. Testing Normalized Boundary Values:")
    normalized_tests = [
        ("EQ Eight", "1 Frequency A", 0.0),
        ("EQ Eight", "1 Frequency A", 1.0),
        ("EQ Eight", "1 Gain A", 0.0),
        ("EQ Eight", "1 Gain A", 1.0),
    ]
    
    for device, param, normalized in normalized_tests:
        try:
            musical = normalized_to_musical(device, param, normalized)
            back_to_normalized = musical_to_normalized(device, param, musical)
            print(f"  {device} {param}: {normalized} -> {musical:.3f} -> {back_to_normalized:.4f}")
        except Exception as e:
            print(f"  {device} {param}: {normalized} -> Error: {e}")

def main():
    """Run all parameter validation tests."""
    print("Parameter Validation and Scaling System Test")
    print("=" * 50)
    
    try:
        test_supported_devices()
        test_eq_eight_parameters()
        test_compressor_parameters()
        test_parameter_validation()
        test_parameter_info()
        test_edge_cases()
        
        print("\n" + "=" * 50)
        print("All tests completed!")
        
    except Exception as e:
        print(f"\nTest failed with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
