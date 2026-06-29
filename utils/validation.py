"""
Validation utilities for address data - Enhanced with international support
"""
import re
from typing import Dict, List, Tuple, Any


class AddressValidator:
    """Comprehensive address validation system"""
    
    # Country-specific postal code patterns
    POSTAL_CODE_PATTERNS = {
        'US': r'^\d{5}(-\d{4})?$',  # 12345 or 12345-6789
        'UK': r'^[A-Z]{1,2}\d{1,2}[A-Z]?\s?\d[A-Z]{2}$',  # SW1A 1AA
        'CA': r'^[A-Z]\d[A-Z]\s?\d[A-Z]\d$',  # K1A 0B1
        'DE': r'^\d{5}$',  # 12345
        'FR': r'^\d{5}$',  # 75001
        'IT': r'^\d{5}$',  # 00100
        'ES': r'^\d{5}$',  # 28001
        'AU': r'^\d{4}$',  # 2000
        'JP': r'^\d{3}-\d{4}$',  # 100-0001
        'CN': r'^\d{6}$',  # 100000
        'generic': r'^[A-Z0-9\s-]{3,15}$'
    }
    
    # House number patterns by country
    HOUSE_NUMBER_PATTERNS = {
        'US': r'^\d+[A-Za-z]?(\s(1?2)?\/2)?$',  # 123, 123A, 123 1/2
        'UK': r'^[\d]+[A-Za-z]?(\s-\s\d+[A-Za-z])?$',  # 1, 1A, 1-3
        'DE': r'^\d+[a-z]?$',  # 1, 1a
        'FR': r'^\d+\s?(bis|ter|quater)?$',  # 1, 1 bis
        'generic': r'^[\d\-A-Za-z/\.]+$'
    }


def validate_house_number(house_number, country='US'):
    """
    Validate house number format with country-specific rules
    
    Returns:
        (is_valid, error_message)
    """
    if house_number is None or house_number == '':
        return False, "House number cannot be empty"
    
    house_number = str(house_number).strip()
    
    # Get country-specific pattern
    pattern = AddressValidator.HOUSE_NUMBER_PATTERNS.get(country, AddressValidator.HOUSE_NUMBER_PATTERNS['generic'])
    
    if not re.match(pattern, house_number):
        return False, f"Invalid house number format for {country}: {house_number}"
    
    return True, ""





def validate_postal_code(postal_code, country='US'):
    """
    Validate postal code format for different countries
    
    Returns:
        (is_valid, error_message)
    """
    if postal_code is None or postal_code == '':
        return True, ""  # Optional field
    
    postal_code = str(postal_code).strip().upper()
    
    pattern = AddressValidator.POSTAL_CODE_PATTERNS.get(country, AddressValidator.POSTAL_CODE_PATTERNS['generic'])
    
    if not re.match(pattern, postal_code):
        return False, f"Invalid postal code format for {country}"
    
    return True, ""


def validate_street_name(street_name):
    """
    Validate street name with length and character checks
    
    Returns:
        (is_valid, error_message)
    """
    if street_name is None or street_name == '':
        return False, "Street name cannot be empty"
    
    street_name = str(street_name).strip()
    
    if len(street_name) < 2:
        return False, "Street name must be at least 2 characters"
    
    if len(street_name) > 200:
        return False, "Street name is too long (max 200 characters)"
    
    # Check for valid characters
    if not re.match(r'^[A-Za-z0-9\s\-\.\']+$', street_name):
        return False, "Street name contains invalid characters"
    
    return True, ""


def validate_full_address(address):
    """
    Validate a complete address
    
    Returns:
        (is_valid, list_of_errors)
    """
    errors = []
    
    if not address:
        return False, ["Address cannot be None"]
    
    # Check house number
    if hasattr(address, 'house_number'):
        valid, msg = validate_house_number(address.house_number)
        if not valid:
            errors.append(msg)
    
    # Check street name
    if hasattr(address, 'street_name'):
        valid, msg = validate_street_name(address.street_name)
        if not valid:
            errors.append(msg)
    
    # Check postal code
    if hasattr(address, 'postal_code'):
        valid, msg = validate_postal_code(address.postal_code)
        if not valid:
            errors.append(msg)
    
    return len(errors) == 0, errors


def check_duplicate_addresses(addresses):
    """
    Find duplicate addresses in a list
    
    Returns:
        List of (address, count) tuples for duplicates
    """
    from collections import Counter
    
    address_strings = []
    
    for addr in addresses:
        if hasattr(addr, 'full_address') and addr.full_address:
            address_strings.append(addr.full_address)
    
    counter = Counter(address_strings)
    
    duplicates = [(addr, count) for addr, count in counter.items() if count > 1]
    
    return duplicates


def check_numbering_gaps(addresses_on_road, side='both'):
    """
    Check for gaps in house numbering sequence
    
    Args:
        addresses_on_road: List of addresses on the same road
        side: 'left', 'right', or 'both'
    
    Returns:
        List of gap information
    """
    gaps = []
    
    # Separate odd and even numbers
    odd_numbers = []
    even_numbers = []
    
    for addr in addresses_on_road:
        if hasattr(addr, 'house_number') and addr.house_number:
            num = int(addr.house_number)
            if num % 2 == 0:
                even_numbers.append(num)
            else:
                odd_numbers.append(num)
    
    # Check odd numbers
    if side in ['left', 'both'] and len(odd_numbers) > 1:
        odd_numbers.sort()
        for i in range(len(odd_numbers) - 1):
            expected_next = odd_numbers[i] + 2
            actual_next = odd_numbers[i + 1]
            
            if actual_next > expected_next:
                gaps.append({
                    'side': 'odd',
                    'gap_start': odd_numbers[i],
                    'gap_end': actual_next,
                    'missing_numbers': list(range(expected_next, actual_next, 2))
                })
    
    # Check even numbers
    if side in ['right', 'both'] and len(even_numbers) > 1:
        even_numbers.sort()
        for i in range(len(even_numbers) - 1):
            expected_next = even_numbers[i] + 2
            actual_next = even_numbers[i + 1]
            
            if actual_next > expected_next:
                gaps.append({
                    'side': 'even',
                    'gap_start': even_numbers[i],
                    'gap_end': actual_next,
                    'missing_numbers': list(range(expected_next, actual_next, 2))
                })
    
    return gaps


def suggest_address_corrections(address):
    """
    Suggest corrections for an address
    
    Returns:
        List of suggestions
    """
    suggestions = []
    
    # Check for common issues
    if hasattr(address, 'street_name'):
        street = str(address.street_name)
        
        # Check for lowercase
        if street != street.title():
            suggestions.append({
                'field': 'street_name',
                'current': street,
                'suggested': street.title(),
                'reason': 'Street name should be title case'
            })
        
        # Check for abbreviations that should be expanded
        abbreviations = {
            'St': 'Street',
            'Ave': 'Avenue',
            'Rd': 'Road',
            'Dr': 'Drive',
            'Blvd': 'Boulevard',
            'Ln': 'Lane'
        }
        
        for abbr, full in abbreviations.items():
            if street.endswith(f' {abbr}'):
                suggestions.append({
                    'field': 'street_name',
                    'current': street,
                    'suggested': street.replace(f' {abbr}', f' {full}'),
                    'reason': f'Expand abbreviation: {abbr} → {full}'
                })
    
    return suggestions

class DataQualityReport:
    """Generate comprehensive data quality reports"""
    
    def __init__(self):
        self.total_records = 0
        self.issues = []
        self.warnings = []
        self.stats = {}
    
    def check_addresses(self, addresses: List[Any], country: str = 'US') -> Dict:
        """Generate quality report for address dataset"""
        self.total_records = len(addresses)
        self.issues = []
        self.warnings = []
        
        # Statistics
        valid_house_numbers = 0
        valid_postal_codes = 0
        valid_street_names = 0
        empty_addresses = 0
        
        for idx, addr in enumerate(addresses):
            # Check house number
            if hasattr(addr, 'house_number'):
                valid, msg = validate_house_number(addr.house_number, country)
                if valid:
                    valid_house_numbers += 1
                else:
                    self.issues.append({
                        'record': idx,
                        'field': 'house_number',
                        'issue': msg
                    })
            
            # Check street name
            if hasattr(addr, 'street_name'):
                valid, msg = validate_street_name(addr.street_name)
                if valid:
                    valid_street_names += 1
                else:
                    self.issues.append({
                        'record': idx,
                        'field': 'street_name',
                        'issue': msg
                    })
            
            # Check postal code
            if hasattr(addr, 'postal_code'):
                valid, msg = validate_postal_code(addr.postal_code, country)
                if valid:
                    valid_postal_codes += 1
                elif addr.postal_code:  # Only warn if not empty
                    self.warnings.append({
                        'record': idx,
                        'field': 'postal_code',
                        'warning': msg
                    })
            
            # Check for empty addresses
            if not (hasattr(addr, 'house_number') and addr.house_number):
                empty_addresses += 1
        
        self.stats = {
            'total_records': self.total_records,
            'valid_house_numbers': valid_house_numbers,
            'valid_street_names': valid_street_names,
            'valid_postal_codes': valid_postal_codes,
            'empty_addresses': empty_addresses,
            'issue_count': len(self.issues),
            'warning_count': len(self.warnings),
            'quality_score': (valid_house_numbers + valid_street_names) / (self.total_records * 2) * 100 if self.total_records > 0 else 0
        }
        
        return self.get_report()
    
    def get_report(self) -> Dict:
        """Get quality report"""
        return {
            'summary': {
                'total_records': self.total_records,
                'quality_score': f"{self.stats.get('quality_score', 0):.1f}%",
                'issues': len(self.issues),
                'warnings': len(self.warnings)
            },
            'statistics': self.stats,
            'critical_issues': self.issues[:20],  # Top 20 issues
            'warnings': self.warnings[:20]
        }


class DuplicateDetector:
    """Detect and suggest merging of duplicate addresses"""
    
    def __init__(self, similarity_threshold=0.85):
        self.threshold = similarity_threshold
    
    def find_duplicates(self, addresses: List[Any]) -> List[List[int]]:
        """Find potential duplicate addresses using string similarity"""
        from difflib import SequenceMatcher
        
        duplicates = []
        checked = set()
        
        for i, addr1 in enumerate(addresses):
            if i in checked:
                continue
            
            duplicate_group = [i]
            
            for j, addr2 in enumerate(addresses[i+1:], start=i+1):
                if j in checked:
                    continue
                
                # Build comparable strings
                str1 = self._address_to_string(addr1).lower()
                str2 = self._address_to_string(addr2).lower()
                
                # Calculate similarity
                ratio = SequenceMatcher(None, str1, str2).ratio()
                
                if ratio >= self.threshold:
                    duplicate_group.append(j)
                    checked.add(j)
            
            if len(duplicate_group) > 1:
                duplicates.append(duplicate_group)
                checked.add(i)
        
        return duplicates
    
    def _address_to_string(self, addr: Any) -> str:
        """Convert address to comparable string"""
        parts = []
        
        if hasattr(addr, 'house_number') and addr.house_number:
            parts.append(str(addr.house_number))
        if hasattr(addr, 'street_name') and addr.street_name:
            parts.append(str(addr.street_name))
        if hasattr(addr, 'postal_code') and addr.postal_code:
            parts.append(str(addr.postal_code))
        
        return ' '.join(parts)
    
    def suggest_merge(self, addresses: List[Any], duplicate_indices: List[int]) -> Dict:
        """Suggest how to merge duplicate addresses"""
        if not duplicate_indices:
            return {}
        
        merge_suggestion = {
            'indices': duplicate_indices,
            'suggested_primary': duplicate_indices[0],
            'records': []
        }
        
        for idx in duplicate_indices:
            merge_suggestion['records'].append({
                'index': idx,
                'address': self._address_to_string(addresses[idx])
            })
        
        return merge_suggestion


def validate_full_address(address, country='US'):
    """
    Validate a complete address with country-specific rules
    
    Returns:
        (is_valid, list_of_errors)
    """
    errors = []
    
    if not address:
        return False, ["Address cannot be None"]
    
    # Check house number
    if hasattr(address, 'house_number'):
        valid, msg = validate_house_number(address.house_number, country)
        if not valid:
            errors.append(msg)
    
    # Check street name
    if hasattr(address, 'street_name'):
        valid, msg = validate_street_name(address.street_name)
        if not valid:
            errors.append(msg)
    
    # Check postal code
    if hasattr(address, 'postal_code'):
        valid, msg = validate_postal_code(address.postal_code, country)
        if not valid:
            errors.append(msg)
    
    return len(errors) == 0, errors


def check_duplicate_addresses(addresses):
    """
    Find duplicate addresses in a list
    
    Returns:
        List of (address, count) tuples for duplicates
    """
    from collections import Counter
    
    address_strings = []
    
    for addr in addresses:
        if hasattr(addr, 'full_address') and addr.full_address:
            address_strings.append(addr.full_address)
    
    counter = Counter(address_strings)
    
    duplicates = [(addr, count) for addr, count in counter.items() if count > 1]
    
    return duplicates


def check_numbering_gaps(addresses_on_road, side='both'):
    """
    Check for gaps in house numbering sequence
    
    Args:
        addresses_on_road: List of addresses on the same road
        side: 'left', 'right', or 'both'
    
    Returns:
        List of gap information
    """
    gaps = []
    
    # Separate odd and even numbers
    odd_numbers = []
    even_numbers = []
    
    for addr in addresses_on_road:
        if hasattr(addr, 'house_number') and addr.house_number:
            try:
                num = int(addr.house_number.split()[0])  # Extract first number
                if num % 2 == 0:
                    even_numbers.append(num)
                else:
                    odd_numbers.append(num)
            except (ValueError, AttributeError):
                continue
    
    # Check odd numbers
    if side in ['left', 'both'] and len(odd_numbers) > 1:
        odd_numbers.sort()
        for i in range(len(odd_numbers) - 1):
            expected_next = odd_numbers[i] + 2
            actual_next = odd_numbers[i + 1]
            
            if actual_next > expected_next:
                gaps.append({
                    'side': 'odd',
                    'gap_start': odd_numbers[i],
                    'gap_end': actual_next,
                    'missing_numbers': list(range(expected_next, actual_next, 2))
                })
    
    # Check even numbers
    if side in ['right', 'both'] and len(even_numbers) > 1:
        even_numbers.sort()
        for i in range(len(even_numbers) - 1):
            expected_next = even_numbers[i] + 2
            actual_next = even_numbers[i + 1]
            
            if actual_next > expected_next:
                gaps.append({
                    'side': 'even',
                    'gap_start': even_numbers[i],
                    'gap_end': actual_next,
                    'missing_numbers': list(range(expected_next, actual_next, 2))
                })
    
    return gaps


def suggest_address_corrections(address):
    """
    Suggest corrections for an address
    
    Returns:
        List of suggestions
    """
    suggestions = []
    
    # Check for common issues
    if hasattr(address, 'street_name'):
        street = str(address.street_name)
        
        # Check for lowercase
        if street != street.title():
            suggestions.append({
                'field': 'street_name',
                'current': street,
                'suggested': street.title(),
                'reason': 'Street name should be title case'
            })
        
        # Check for abbreviations that should be expanded
        abbreviations = {
            'St': 'Street',
            'Ave': 'Avenue',
            'Rd': 'Road',
            'Dr': 'Drive',
            'Blvd': 'Boulevard',
            'Ln': 'Lane',
            'Pl': 'Place',
            'Ct': 'Court',
            'Pkg': 'Parkway'
        }
        
        for abbr, full in abbreviations.items():
            if street.endswith(f' {abbr}'):
                suggestions.append({
                    'field': 'street_name',
                    'current': street,
                    'suggested': street.replace(f' {abbr}', f' {full}'),
                    'reason': f'Expand abbreviation: {abbr} → {full}'
                })
    
    return suggestions