#!/usr/bin/env python3
"""
Test script for Polarion License Manager
This script tests the core functionality without requiring database access.
"""

import sys
import os
from polarion_license_manager import PolarionLicenseManager, User, LicenseEntry

def test_license_parsing():
    """Test license configuration parsing"""
    print("Testing license configuration parsing...")
    
    # Sample license configuration
    config_text = """# ------------------------------- POLARION ALM --------------------------------
# NAMED USERS:
namedALMUser1=admin
namedALMUser2=alm
# namedALMUser3=john.doe        (commented out)

# CONCURRENT USERS:
concurrentALMUser1=bob.jones

# -------------------------------- POLARION QA --------------------------------
# NAMED USERS:
# namedQAUser1=admin           (no active named QA users)

# CONCURRENT USERS:
concurrentQAUser1=s_Koblenz_CI
concurrentQAUser2=david.brown

# ----------------------------- POLARION REQUIREMENTS -----------------------------
# NAMED USERS:
namedRequirementsUser1=benjamins
namedRequirementsUser2=barakd

# CONCURRENT USERS:
concurrentRequirementsUser1=drorp
concurrentRequirementsUser2=zivk
concurrentRequirementsUser10=eyal
concurrentRequirementsUser5000=zohara    (ignore index >= 5000)
"""
    
    manager = PolarionLicenseManager()
    
    # Test parsing
    if manager.parse_license_configuration(config_text):
        print("✓ License parsing successful")
        
        # Count active entries
        active_entries = [e for e in manager.license_entries if e.is_active]
        print(f"✓ Found {len(active_entries)} active license entries")
        
        # Verify specific entries
        expected_entries = [
            ('admin', 'Named', 'ALM'),
            ('alm', 'Named', 'ALM'),
            ('bob.jones', 'Concurrent', 'ALM'),
            ('s_Koblenz_CI', 'Concurrent', 'QA'),
            ('david.brown', 'Concurrent', 'QA'),
            ('benjamins', 'Named', 'Requirements'),
            ('barakd', 'Named', 'Requirements'),
            ('drorp', 'Concurrent', 'Requirements'),
            ('zivk', 'Concurrent', 'Requirements'),
            ('eyal', 'Concurrent', 'Requirements')
        ]
        
        for user_id, assignment_type, license_type in expected_entries:
            found = any(
                e.user_id == user_id and 
                e.assignment_type == assignment_type and 
                e.license_type == license_type and 
                e.is_active
                for e in manager.license_entries
            )
            if found:
                print(f"✓ Found {assignment_type} {license_type} license for {user_id}")
            else:
                print(f"✗ Missing {assignment_type} {license_type} license for {user_id}")
                return False
        
        # Verify placeholder entries are ignored
        placeholder_found = any(
            e.user_id == 'zohara' and e.is_active
            for e in manager.license_entries
        )
        if not placeholder_found:
            print("✓ Placeholder entries (index >= 5000) correctly ignored")
        else:
            print("✗ Placeholder entries not ignored")
            return False
            
    else:
        print("✗ License parsing failed")
        return False
    
    return True

def test_user_management():
    """Test user management functionality"""
    print("\nTesting user management...")
    
    manager = PolarionLicenseManager()
    
    # Add sample users
    users = [
        User("admin", "Administrator", "admin@company.com"),
        User("john.doe", "John Doe", "john.doe@company.com"),
        User("jane.smith", "Jane Smith", "jane.smith@company.com"),
        User("bob.jones", "Bob Jones", "bob.jones@company.com")
    ]
    
    for user in users:
        manager.users[user.user_id.lower()] = user
    
    print(f"✓ Added {len(users)} test users")
    
    # Test user finding
    test_cases = [
        ("admin", "admin"),
        ("john.doe@company.com", "john.doe"),
        ("Jane Smith", "jane.smith"),
        ("BOB.JONES", "bob.jones"),
        ("nonexistent", None)
    ]
    
    for identifier, expected_user_id in test_cases:
        user = manager.find_user_by_identifier(identifier)
        if expected_user_id is None:
            if user is None:
                print(f"✓ Correctly found no user for '{identifier}'")
            else:
                print(f"✗ Incorrectly found user '{user.user_id}' for '{identifier}'")
                return False
        else:
            if user and user.user_id == expected_user_id:
                print(f"✓ Correctly found user '{user.user_id}' for '{identifier}'")
            else:
                print(f"✗ Failed to find user '{expected_user_id}' for '{identifier}'")
                return False
    
    return True

def test_license_operations():
    """Test license operations"""
    print("\nTesting license operations...")
    
    manager = PolarionLicenseManager()
    
    # Add test users
    users = [
        User("admin", "Administrator", "admin@company.com"),
        User("john.doe", "John Doe", "john.doe@company.com"),
        User("jane.smith", "Jane Smith", "jane.smith@company.com")
    ]
    
    for user in users:
        manager.users[user.user_id.lower()] = user
    
    # Test adding licenses
    if manager.add_user_license(users[0], "ALM", "Named"):
        print("✓ Successfully added Named ALM license for admin")
    else:
        print("✗ Failed to add license for admin")
        return False
    
    if manager.add_user_license(users[1], "Requirements", "Concurrent"):
        print("✓ Successfully added Concurrent Requirements license for john.doe")
    else:
        print("✗ Failed to add license for john.doe")
        return False
    
    # Test duplicate license prevention
    if not manager.add_user_license(users[0], "QA", "Named"):
        print("✓ Correctly prevented duplicate license for admin")
    else:
        print("✗ Failed to prevent duplicate license")
        return False
    
    # Test license switching
    if manager.switch_user_license(users[0], "ALM", "Named", "QA", "Named"):
        print("✓ Successfully switched admin from ALM to QA")
    else:
        print("✗ Failed to switch license")
        return False
    
    # Test removing license
    if manager.remove_user_license(users[1].user_id, "Requirements", "Concurrent"):
        print("✓ Successfully removed license for john.doe")
    else:
        print("✗ Failed to remove license")
        return False
    
    # Verify changes were recorded
    if len(manager.changes) >= 4:
        print(f"✓ Recorded {len(manager.changes)} changes")
    else:
        print(f"✗ Expected at least 4 changes, got {len(manager.changes)}")
        return False
    
    return True

def test_validation():
    """Test validation functionality"""
    print("\nTesting validation...")
    
    manager = PolarionLicenseManager()
    
    # Add test users
    users = [
        User("admin", "Administrator", "admin@company.com"),
        User("john.doe", "John Doe", "john.doe@company.com")
    ]
    
    for user in users:
        manager.users[user.user_id.lower()] = user
    
    # Add some license entries
    manager.add_user_license(users[0], "ALM", "Named")
    manager.add_user_license(users[1], "Requirements", "Concurrent")
    
    # Test validation
    errors = manager.validate_changes()
    if not errors:
        print("✓ Validation passed with no errors")
    else:
        print(f"✗ Validation found errors: {errors}")
        return False
    
    return True

def test_output_generation():
    """Test output generation"""
    print("\nTesting output generation...")
    
    manager = PolarionLicenseManager()
    
    # Add test users and licenses
    users = [
        User("admin", "Administrator", "admin@company.com"),
        User("john.doe", "John Doe", "john.doe@company.com")
    ]
    
    for user in users:
        manager.users[user.user_id.lower()] = user
    
    manager.add_user_license(users[0], "ALM", "Named")
    manager.add_user_license(users[1], "Requirements", "Concurrent")
    
    # Test change summary generation
    summary = manager.generate_change_summary()
    if "ADDED USERS:" in summary and "admin" in summary and "john.doe" in summary:
        print("✓ Change summary generated correctly")
    else:
        print("✗ Change summary generation failed")
        return False
    
    # Test updated configuration generation
    updated_config = manager.update_license_config_text()
    if "namedALMUser1=admin" in updated_config and "concurrentRequirementsUser1=john.doe" in updated_config:
        print("✓ Updated configuration generated correctly")
    else:
        print("✗ Updated configuration generation failed")
        return False
    
    return True

def main():
    """Run all tests"""
    print("=" * 60)
    print("POLARION LICENSE MANAGER - TEST SUITE")
    print("=" * 60)
    
    tests = [
        ("License Parsing", test_license_parsing),
        ("User Management", test_user_management),
        ("License Operations", test_license_operations),
        ("Validation", test_validation),
        ("Output Generation", test_output_generation)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                print(f"\n✓ {test_name} test PASSED")
                passed += 1
            else:
                print(f"\n✗ {test_name} test FAILED")
        except Exception as e:
            print(f"\n✗ {test_name} test FAILED with exception: {e}")
    
    print("\n" + "=" * 60)
    print(f"TEST RESULTS: {passed}/{total} tests passed")
    print("=" * 60)
    
    if passed == total:
        print("🎉 All tests passed! The Polarion License Manager is working correctly.")
        return 0
    else:
        print("❌ Some tests failed. Please check the implementation.")
        return 1

if __name__ == "__main__":
    sys.exit(main()) 