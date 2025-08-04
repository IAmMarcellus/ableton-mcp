# Parameter conversion functions for Ableton Live devices
# Handles bidirectional conversion between musical values and normalized 0-1 range

import math
import logging
from typing import Union, Optional
from .parameter_schemas import (
    ParameterSchema, ScalingType, ParameterUnit,
    get_parameter_schema, get_device_schema, list_device_parameters
)

logger = logging.getLogger("AbletonMCPServer")

class ParameterConversionError(Exception):
    """Raised when parameter conversion fails."""
    pass

class ParameterValidationError(Exception):
    """Raised when parameter validation fails."""
    pass

def musical_to_normalized(device_name: str, parameter_name: str, musical_value: Union[float, int, str]) -> float:
    """
    Convert a musical value to Ableton's normalized 0-1 range.
    
    Args:
        device_name: Name of the device
        parameter_name: Name of the parameter
        musical_value: Value in musical units (Hz, dB, ms, etc.)
        
    Returns:
        Normalized value between 0.0 and 1.0
        
    Raises:
        ParameterConversionError: If conversion fails
        ParameterValidationError: If value is invalid
    """
    try:
        # Input validation
        if not device_name or not isinstance(device_name, str):
            raise ParameterValidationError(f"Invalid device name: {device_name}")
        if not parameter_name or not isinstance(parameter_name, str):
            raise ParameterValidationError(f"Invalid parameter name: {parameter_name}")
        
        # Get schema
        schema = get_parameter_schema(device_name, parameter_name)
        if not schema:
            # Try case-insensitive parameter name matching
            param_lower = parameter_name.lower()
            device_schema = get_device_schema(device_name)
            if device_schema:
                for param in device_schema:
                    if param.lower() == param_lower:
                        logger.warning(f"Using case-corrected parameter name '{param}' instead of '{parameter_name}'")
                        parameter_name = param
                        schema = get_parameter_schema(device_name, parameter_name)
                        break
            
            if not schema:
                available_params = list_device_parameters(device_name)
                suggestion = ""
                if available_params:
                    suggestion = f" Available parameters: {', '.join(available_params[:5])}"
                    if len(available_params) > 5:
                        suggestion += f" and {len(available_params) - 5} more..."
                
                raise ParameterConversionError(
                    f"No schema found for {device_name} parameter '{parameter_name}'.{suggestion}"
                )
        
        # Validate the musical value
        validated_value = validate_musical_value(schema, musical_value)
        
        # Convert based on scaling type
        try:
            if schema.scaling == ScalingType.LINEAR:
                return _linear_to_normalized(validated_value, schema.range_min, schema.range_max)
            
            elif schema.scaling == ScalingType.LOGARITHMIC:
                return _logarithmic_to_normalized(validated_value, schema.range_min, schema.range_max)
            
            elif schema.scaling == ScalingType.EXPONENTIAL:
                return _exponential_to_normalized(validated_value, schema.range_min, schema.range_max)
            
            elif schema.scaling == ScalingType.CUSTOM:
                return _custom_to_normalized(validated_value, schema)
            
            else:
                raise ParameterConversionError(f"Unknown scaling type: {schema.scaling}")
                
        except (ValueError, ZeroDivisionError, OverflowError) as e:
            # Handle mathematical errors during conversion
            raise ParameterConversionError(
                f"Error converting {validated_value} to normalized value: {str(e)}. "
                f"This may be due to an invalid value for this parameter's scaling type."
            )
            
    except ParameterValidationError:
        # Re-raise validation errors as they're already well-formed
        raise
    except Exception as e:
        # Catch any other unexpected errors
        logger.error(f"Unexpected error in musical_to_normalized: {str(e)}")
        raise ParameterConversionError(
            f"Failed to convert musical value {musical_value} for {device_name} parameter '{parameter_name}': {str(e)}"
        )

def normalized_to_musical(device_name: str, parameter_name: str, normalized_value: float) -> Union[float, str]:
    """
    Convert a normalized 0-1 value to musical units.
    
    Args:
        device_name: Name of the device
        parameter_name: Name of the parameter
        normalized_value: Normalized value between 0.0 and 1.0
        
    Returns:
        Value in musical units
        
    Raises:
        ParameterConversionError: If conversion fails
        ParameterValidationError: If normalized value is invalid
    """
    try:
        # Input validation
        if not device_name or not isinstance(device_name, str):
            raise ParameterValidationError(f"Invalid device name: {device_name}")
        if not parameter_name or not isinstance(parameter_name, str):
            raise ParameterValidationError(f"Invalid parameter name: {parameter_name}")
        
        # Validate normalized value
        if normalized_value is None:
            raise ParameterValidationError("Normalized value cannot be None")
            
        try:
            normalized_value = float(normalized_value)
        except (ValueError, TypeError):
            raise ParameterValidationError(
                f"Normalized value must be a number, got {type(normalized_value).__name__}: {normalized_value}"
            )
            
        if math.isnan(normalized_value) or math.isinf(normalized_value):
            raise ParameterValidationError(f"Normalized value cannot be NaN or infinity, got {normalized_value}")
            
        if not 0.0 <= normalized_value <= 1.0:
            # Clamp to valid range with warning
            original_value = normalized_value
            normalized_value = max(0.0, min(normalized_value, 1.0))
            logger.warning(
                f"Normalized value {original_value} out of range [0.0, 1.0]. "
                f"Clamping to {normalized_value}."
            )
        
        # Get schema with case-insensitive fallback
        schema = get_parameter_schema(device_name, parameter_name)
        if not schema:
            # Try case-insensitive parameter name matching
            param_lower = parameter_name.lower()
            device_schema = get_device_schema(device_name)
            if device_schema:
                for param in device_schema:
                    if param.lower() == param_lower:
                        logger.warning(f"Using case-corrected parameter name '{param}' instead of '{parameter_name}'")
                        parameter_name = param
                        schema = get_parameter_schema(device_name, parameter_name)
                        break
            
            if not schema:
                available_params = list_device_parameters(device_name)
                suggestion = ""
                if available_params:
                    suggestion = f" Available parameters: {', '.join(available_params[:5])}"
                    if len(available_params) > 5:
                        suggestion += f" and {len(available_params) - 5} more..."
                
                raise ParameterConversionError(
                    f"No schema found for {device_name} parameter '{parameter_name}'.{suggestion}"
                )
        
        # Convert based on scaling type
        try:
            if schema.scaling == ScalingType.LINEAR:
                return _normalized_to_linear(normalized_value, schema.range_min, schema.range_max)
            
            elif schema.scaling == ScalingType.LOGARITHMIC:
                return _normalized_to_logarithmic(normalized_value, schema.range_min, schema.range_max)
            
            elif schema.scaling == ScalingType.EXPONENTIAL:
                return _normalized_to_exponential(normalized_value, schema.range_min, schema.range_max)
            
            elif schema.scaling == ScalingType.CUSTOM:
                return _normalized_to_custom(normalized_value, schema)
            
            else:
                raise ParameterConversionError(f"Unknown scaling type: {schema.scaling}")
                
        except (ValueError, ZeroDivisionError, OverflowError) as e:
            # Handle mathematical errors during conversion
            raise ParameterConversionError(
                f"Error converting normalized value {normalized_value} to musical units: {str(e)}. "
                f"This may be due to an issue with the parameter's scaling configuration."
            )
            
    except ParameterValidationError:
        # Re-raise validation errors as they're already well-formed
        raise
    except Exception as e:
        # Catch any other unexpected errors
        logger.error(f"Unexpected error in normalized_to_musical: {str(e)}")
        raise ParameterConversionError(
            f"Failed to convert normalized value {normalized_value} for {device_name} parameter '{parameter_name}': {str(e)}"
        )

def validate_musical_value(schema: ParameterSchema, value: Union[float, int, str]) -> Union[float, int, str]:
    """
    Validate a musical value against the parameter schema.
    
    Args:
        schema: Parameter schema
        value: Value to validate
        
    Returns:
        Validated value
        
    Raises:
        ParameterValidationError: If value is invalid
    """
    if schema is None:
        raise ParameterValidationError("Cannot validate value: schema is None")
        
    # Handle None or empty values
    if value is None:
        raise ParameterValidationError("Value cannot be None")
    if isinstance(value, str) and not value.strip():
        raise ParameterValidationError("Value cannot be an empty string")
    
    # Handle discrete/allowed values
    if schema.allowed_values:
        if isinstance(value, str):
            # Case-insensitive matching for string values
            value_lower = value.lower()
            for allowed_value in schema.allowed_values:
                if isinstance(allowed_value, str) and allowed_value.lower() == value_lower:
                    return allowed_value  # Return the correctly cased value
            
            # If we get here, no match was found
            raise ParameterValidationError(
                f"Value '{value}' not in allowed values: {schema.allowed_values}. "
                f"Did you mean one of these? {', '.join(str(v) for v in schema.allowed_values)}"
            )
        elif isinstance(value, (int, float)):
            # Convert numeric index to string value
            try:
                index = int(value)
                if 0 <= index < len(schema.allowed_values):
                    return schema.allowed_values[index]
                else:
                    raise ParameterValidationError(
                        f"Index {index} out of range for allowed values (0-{len(schema.allowed_values)-1}). "
                        f"Available values: {schema.allowed_values}"
                    )
            except (ValueError, TypeError):
                # Try to match the numeric value directly if it's in allowed_values
                for allowed_value in schema.allowed_values:
                    if isinstance(allowed_value, (int, float)) and abs(allowed_value - value) < 1e-6:
                        return allowed_value
                
                raise ParameterValidationError(
                    f"Invalid value {value} for parameter with allowed values: {schema.allowed_values}"
                )
    
    # Handle numeric values
    if isinstance(value, str):
        try:
            # Handle percentage strings (e.g., "50%")
            if value.endswith('%') and schema.unit == ParameterUnit.PERCENT:
                try:
                    value = float(value.rstrip('%'))
                except ValueError:
                    raise ParameterValidationError(f"Cannot parse percentage value: '{value}'")
            # Handle dB strings (e.g., "-3dB" or "-3 dB")
            elif ('db' in value.lower() or 'dB' in value) and schema.unit == ParameterUnit.DB:
                try:
                    value = float(value.lower().replace('db', '').replace('dB', '').strip())
                except ValueError:
                    raise ParameterValidationError(f"Cannot parse dB value: '{value}'")
            # Handle Hz/kHz strings (e.g., "1kHz" or "440Hz")
            elif ('hz' in value.lower() or 'khz' in value.lower()) and schema.unit == ParameterUnit.HZ:
                try:
                    if 'khz' in value.lower() or 'kHz' in value:
                        value = float(value.lower().replace('khz', '').replace('kHz', '').strip()) * 1000
                    else:
                        value = float(value.lower().replace('hz', '').replace('Hz', '').strip())
                except ValueError:
                    raise ParameterValidationError(f"Cannot parse frequency value: '{value}'")
            # Handle ms/s strings (e.g., "100ms" or "1.5s")
            elif ('ms' in value.lower() or 's' == value[-1].lower()) and (schema.unit == ParameterUnit.MS or schema.unit == ParameterUnit.SECONDS):
                try:
                    if 'ms' in value.lower():
                        value = float(value.lower().replace('ms', '').strip())
                    elif 's' == value[-1].lower() and (len(value) == 1 or not value[-2].isalpha()):  # Ensure it's not part of another word
                        value = float(value[:-1].strip())
                        if schema.unit == ParameterUnit.MS:
                            value *= 1000  # Convert seconds to milliseconds
                except ValueError:
                    raise ParameterValidationError(f"Cannot parse time value: '{value}'")
            else:
                # Generic numeric conversion
                try:
                    value = float(value)
                except ValueError:
                    raise ParameterValidationError(
                        f"Cannot convert '{value}' to numeric value. "
                        f"Expected a number with unit {schema.unit.value if schema.unit else 'none'}"
                    )
        except Exception as e:
            # Catch any other parsing errors
            raise ParameterValidationError(f"Error parsing value '{value}': {str(e)}")
    
    if not isinstance(value, (int, float)):
        raise ParameterValidationError(
            f"Value must be numeric, got {type(value)}. "
            f"For this parameter, provide a number between {schema.range_min} and {schema.range_max}"
        )
    
    # Handle special cases like infinity or NaN
    if math.isinf(value) or math.isnan(value):
        raise ParameterValidationError(
            f"Invalid numeric value: {value}. Must be a finite number."
        )
    
    # Check range with improved error messages
    if not schema.range_min <= value <= schema.range_max:
        unit_str = f" {schema.unit.value}" if schema.unit.value else ""
        
        # Suggest closest valid value
        closest_value = max(schema.range_min, min(value, schema.range_max))
        
        raise ParameterValidationError(
            f"Value {value}{unit_str} out of range [{schema.range_min}, {schema.range_max}]{unit_str}. "
            f"Closest valid value would be {closest_value}{unit_str}."
        )
    
    # Check step size with auto-correction option
    if schema.step_size:
        remainder = (value - schema.range_min) % schema.step_size
        if abs(remainder) > 1e-6 and abs(remainder - schema.step_size) > 1e-6:
            # Calculate nearest valid value
            steps = round((value - schema.range_min) / schema.step_size)
            nearest_valid = schema.range_min + (steps * schema.step_size)
            
            # Auto-correct to nearest valid value
            logger.warning(
                f"Value {value} does not align with step size {schema.step_size}. "
                f"Auto-correcting to nearest valid value: {nearest_valid}"
            )
            value = nearest_valid
    
    return value

# Linear scaling functions
def _linear_to_normalized(value: float, range_min: float, range_max: float) -> float:
    """Convert linear value to normalized 0-1 range."""
    return (value - range_min) / (range_max - range_min)

def _normalized_to_linear(normalized: float, range_min: float, range_max: float) -> float:
    """Convert normalized 0-1 value to linear range."""
    return range_min + normalized * (range_max - range_min)

# Logarithmic scaling functions
def _logarithmic_to_normalized(value: float, range_min: float, range_max: float) -> float:
    """Convert logarithmic value to normalized 0-1 range."""
    if value <= 0 or range_min <= 0 or range_max <= 0:
        raise ParameterConversionError("Logarithmic scaling requires positive values")
    
    log_value = math.log(value)
    log_min = math.log(range_min)
    log_max = math.log(range_max)
    
    return (log_value - log_min) / (log_max - log_min)

def _normalized_to_logarithmic(normalized: float, range_min: float, range_max: float) -> float:
    """Convert normalized 0-1 value to logarithmic range."""
    if range_min <= 0 or range_max <= 0:
        raise ParameterConversionError("Logarithmic scaling requires positive range")
    
    log_min = math.log(range_min)
    log_max = math.log(range_max)
    
    log_value = log_min + normalized * (log_max - log_min)
    return math.exp(log_value)

# Exponential scaling functions
def _exponential_to_normalized(value: float, range_min: float, range_max: float) -> float:
    """Convert exponential value to normalized 0-1 range."""
    # Use exponential curve: normalized = (exp(k*value) - exp(k*min)) / (exp(k*max) - exp(k*min))
    # where k is chosen to create appropriate curve steepness
    k = 0.1  # Adjust this for different curve steepness
    
    try:
        exp_value = math.exp(k * value)
        exp_min = math.exp(k * range_min)
        exp_max = math.exp(k * range_max)
        
        return (exp_value - exp_min) / (exp_max - exp_min)
    except OverflowError:
        # Fallback to linear for extreme values
        return _linear_to_normalized(value, range_min, range_max)

def _normalized_to_exponential(normalized: float, range_min: float, range_max: float) -> float:
    """Convert normalized 0-1 value to exponential range."""
    k = 0.1  # Must match the k used in forward conversion
    
    try:
        exp_min = math.exp(k * range_min)
        exp_max = math.exp(k * range_max)
        
        exp_value = exp_min + normalized * (exp_max - exp_min)
        return math.log(exp_value) / k
    except (OverflowError, ValueError):
        # Fallback to linear for extreme values
        return _normalized_to_linear(normalized, range_min, range_max)

# Custom scaling functions
def _custom_to_normalized(value: Union[float, str], schema: ParameterSchema) -> float:
    """Convert custom value to normalized 0-1 range."""
    if schema.allowed_values:
        # Discrete values
        if isinstance(value, str):
            try:
                index = schema.allowed_values.index(value)
                return index / (len(schema.allowed_values) - 1) if len(schema.allowed_values) > 1 else 0.0
            except ValueError:
                raise ParameterConversionError(f"Value '{value}' not found in allowed values")
        else:
            # Numeric index
            index = int(value)
            if 0 <= index < len(schema.allowed_values):
                return index / (len(schema.allowed_values) - 1) if len(schema.allowed_values) > 1 else 0.0
            else:
                raise ParameterConversionError(f"Index {index} out of range")
    
    # Custom converter function
    if schema.custom_converter:
        return schema.custom_converter(value, "to_normalized")
    
    # Fallback to linear
    return _linear_to_normalized(float(value), schema.range_min, schema.range_max)

def _normalized_to_custom(normalized: float, schema: ParameterSchema) -> Union[float, str]:
    """Convert normalized 0-1 value to custom range."""
    if schema.allowed_values:
        # Discrete values
        index = round(normalized * (len(schema.allowed_values) - 1))
        index = max(0, min(index, len(schema.allowed_values) - 1))
        return schema.allowed_values[index]
    
    # Custom converter function
    if schema.custom_converter:
        return schema.custom_converter(normalized, "from_normalized")
    
    # Fallback to linear
    return _normalized_to_linear(normalized, schema.range_min, schema.range_max)

def get_parameter_info(device_name: str, parameter_name: str) -> Optional[dict]:
    """
    Get comprehensive information about a parameter.
    
    Args:
        device_name: Name of the device
        parameter_name: Name of the parameter
        
    Returns:
        Dictionary with parameter information or None if not found
    """
    schema = get_parameter_schema(device_name, parameter_name)
    if not schema:
        return None
    
    info = {
        "device_name": device_name,
        "parameter_name": parameter_name,
        "scaling": schema.scaling.value,
        "range": [schema.range_min, schema.range_max],
        "unit": schema.unit.value,
        "musical_meaning": schema.musical_meaning,
        "step_size": schema.step_size,
        "allowed_values": schema.allowed_values
    }
    
    return info

def format_musical_value(value: Union[float, str], unit: ParameterUnit) -> str:
    """
    Format a musical value with appropriate unit and precision.
    
    Args:
        value: The musical value
        unit: The parameter unit
        
    Returns:
        Formatted string representation
    """
    if isinstance(value, str):
        return value
    
    if unit == ParameterUnit.HZ:
        if value >= 1000:
            return f"{value/1000:.2f} kHz"
        else:
            return f"{value:.1f} Hz"
    elif unit == ParameterUnit.DB:
        return f"{value:+.1f} dB"
    elif unit == ParameterUnit.MS:
        if value >= 1000:
            return f"{value/1000:.2f} s"
        else:
            return f"{value:.1f} ms"
    elif unit == ParameterUnit.SECONDS:
        return f"{value:.2f} s"
    elif unit == ParameterUnit.PERCENT:
        return f"{value:.1f}%"
    elif unit == ParameterUnit.RATIO:
        return f"{value:.1f}:1"
    elif unit == ParameterUnit.SEMITONES:
        return f"{value:+.1f} semitones"
    elif unit == ParameterUnit.BEATS:
        return f"{value} beats"
    else:
        return f"{value:.3f}"

def suggest_musical_value(device_name: str, parameter_name: str, purpose: str = "default") -> Optional[Union[float, str]]:
    """
    Suggest a reasonable musical value for a parameter based on common usage.
    
    Args:
        device_name: Name of the device
        parameter_name: Name of the parameter
        purpose: Purpose context (e.g., "vocal", "drum", "bass")
        
    Returns:
        Suggested musical value or None if no suggestion available
    """
    schema = get_parameter_schema(device_name, parameter_name)
    if not schema:
        return None
    
    # Common musical suggestions based on parameter type and purpose
    param_lower = parameter_name.lower()
    
    # EQ frequency suggestions
    if "frequency" in param_lower and schema.unit == ParameterUnit.HZ:
        if "1" in param_lower or "low" in param_lower:
            return 100.0  # Low frequency
        elif "2" in param_lower or "low-mid" in param_lower:
            return 250.0  # Low-mid frequency
        elif "3" in param_lower or "mid" in param_lower:
            return 1000.0  # Mid frequency
        elif "4" in param_lower or "high-mid" in param_lower:
            return 3000.0  # High-mid frequency
        elif "5" in param_lower or "high" in param_lower:
            return 8000.0  # High frequency
    
    # Compressor suggestions
    if device_name.lower() == "compressor":
        if "ratio" in param_lower:
            return 4.0 if purpose == "vocal" else 6.0
        elif "threshold" in param_lower:
            return -12.0 if purpose == "vocal" else -18.0
        elif "attack" in param_lower:
            return 10.0 if purpose == "vocal" else 3.0
        elif "release" in param_lower:
            return 100.0 if purpose == "vocal" else 50.0
    
    # Default to middle of range for numeric parameters
    if isinstance(schema.range_min, (int, float)) and isinstance(schema.range_max, (int, float)):
        if schema.scaling == ScalingType.LOGARITHMIC:
            # Geometric mean for logarithmic scales
            return math.sqrt(schema.range_min * schema.range_max)
        else:
            # Arithmetic mean for linear scales
            return (schema.range_min + schema.range_max) / 2
    
    # Default to first allowed value for discrete parameters
    if schema.allowed_values:
        return schema.allowed_values[0]
    
    return None
