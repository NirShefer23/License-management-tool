#!/usr/bin/env python3
"""
Polarion License Management Automation Tool

A comprehensive tool for managing Polarion user licenses with database integration,
license configuration parsing, and safe modification operations.

Author: AI Assistant
Version: 1.0
"""

import re
import sys
import json
import logging
from typing import Dict, List, Tuple, Optional, Set
from dataclasses import dataclass
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
import getpass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('polarion_license_manager.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class User:
    """Represents a Polarion user"""
    user_id: str
    full_name: str
    email: str

@dataclass
class LicenseEntry:
    """Represents a license assignment"""
    license_type: str  # ALM, QA, Requirements, Pro, Reviewer
    assignment_type: str  # Named, Concurrent
    index: int
    user_id: str
    line_number: int
    is_active: bool = True

@dataclass
class LicenseChange:
    """Represents a license modification"""
    user_id: str
    user_name: str
    action: str  # 'add', 'remove', 'switch'
    old_license: Optional[str] = None
    new_license: Optional[str] = None
    line_added: Optional[str] = None
    line_removed: Optional[str] = None

class PolarionLicenseManager:
    """Main class for managing Polarion licenses"""
    
    def __init__(self):
        self.users: Dict[str, User] = {}
        self.license_entries: List[LicenseEntry] = []
        self.license_config_text: str = ""
        self.changes: List[LicenseChange] = []
        self.db_connection = None
        
        # License categories and their patterns
        self.license_categories = {
            'ALM': 'ALM',
            'QA': 'QA', 
            'Requirements': 'Requirements',
            'Pro': 'Pro',
            'Reviewer': 'Reviewer'
        }
        
        self.assignment_types = ['Named', 'Concurrent']
        
    def connect_to_database(self, host: str, port: int, database: str, username: str, password: str) -> bool:
        """Connect to Polarion PostgreSQL database"""
        try:
            self.db_connection = psycopg2.connect(
                host=host,
                port=port,
                database=database,
                user=username,
                password=password
            )
            logger.info("Successfully connected to Polarion database")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            return False
    
    def fetch_active_users(self) -> bool:
        """Fetch all active users from Polarion database"""
        if not self.db_connection:
            logger.error("No database connection available")
            return False
            
        try:
            with self.db_connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("""
                    SELECT user_id, full_name, email 
                    FROM polarion.t_user 
                    WHERE user_id IS NOT NULL
                    ORDER BY user_id
                """)
                
                users_data = cursor.fetchall()
                self.users.clear()
                
                for row in users_data:
                    user = User(
                        user_id=row['user_id'],
                        full_name=row['full_name'] or '',
                        email=row['email'] or ''
                    )
                    self.users[user.user_id.lower()] = user
                
                logger.info(f"Fetched {len(self.users)} active users from database")
                return True
                
        except Exception as e:
            logger.error(f"Error fetching users from database: {e}")
            return False
    
    def parse_license_configuration(self, config_text: str) -> bool:
        """Parse the license configuration text"""
        self.license_config_text = config_text
        self.license_entries.clear()
        
        lines = config_text.split('\n')
        current_category = None
        current_assignment_type = None
        
        for line_num, line in enumerate(lines, 1):
            line = line.strip()
            
            # Skip empty lines
            if not line:
                continue
                
            # Check for section headers
            if line.startswith('# ------------------------------- POLARION'):
                for category in self.license_categories:
                    if category in line:
                        current_category = category
                        break
                continue
                
            # Check for assignment type headers
            if line.startswith('# NAMED USERS:'):
                current_assignment_type = 'Named'
                continue
            elif line.startswith('# CONCURRENT USERS:'):
                current_assignment_type = 'Concurrent'
                continue
                
            # Parse license assignment lines
            if current_category and current_assignment_type and '=' in line:
                # Check if line is commented out
                is_active = not line.startswith('#')
                if not is_active:
                    line = line[1:].strip()  # Remove comment symbol
                
                # Parse the assignment
                match = re.match(r'(\w+User)(\d+)=(.+)', line)
                if match:
                    prefix, index_str, user_id = match.groups()
                    index = int(index_str)
                    
                    # Skip placeholder entries (index >= 5000)
                    if index >= 5000:
                        continue
                    
                    # Skip empty user assignments
                    if not user_id.strip():
                        continue
                    
                    license_entry = LicenseEntry(
                        license_type=current_category,
                        assignment_type=current_assignment_type,
                        index=index,
                        user_id=user_id.strip(),
                        line_number=line_num,
                        is_active=is_active
                    )
                    self.license_entries.append(license_entry)
        
        logger.info(f"Parsed {len([e for e in self.license_entries if e.is_active])} active license entries")
        return True
    
    def build_combined_user_license_table(self) -> Dict[str, List[LicenseEntry]]:
        """Build combined table of users and their licenses"""
        user_licenses: Dict[str, List[LicenseEntry]] = {}
        
        # Initialize with all users
        for user_id, user in self.users.items():
            user_licenses[user_id] = []
        
        # Add license assignments
        for entry in self.license_entries:
            if entry.is_active:
                user_id_lower = entry.user_id.lower()
                if user_id_lower in user_licenses:
                    user_licenses[user_id_lower].append(entry)
                else:
                    # User not in active database (stale license)
                    user_licenses[entry.user_id] = [entry]
        
        return user_licenses
    
    def find_user_by_identifier(self, identifier: str) -> Optional[User]:
        """Find user by various identifiers (email, name, user_id)"""
        identifier = identifier.strip().lower()
        
        # Direct user_id match
        if identifier in self.users:
            return self.users[identifier]
        
        # Email match
        for user in self.users.values():
            if user.email.lower() == identifier:
                return user
        
        # Full name match (case insensitive)
        for user in self.users.values():
            if user.full_name.lower() == identifier:
                return user
        
        # Partial name match
        matching_users = []
        for user in self.users.values():
            if identifier in user.full_name.lower() or identifier in user.user_id.lower():
                matching_users.append(user)
        
        if len(matching_users) == 1:
            return matching_users[0]
        elif len(matching_users) > 1:
            logger.warning(f"Multiple users found for '{identifier}': {[u.user_id for u in matching_users]}")
            return None
        
        return None
    
    def query_user_licenses(self, identifiers: List[str]) -> List[Dict]:
        """Query license status for specific users"""
        results = []
        user_licenses = self.build_combined_user_license_table()
        
        for identifier in identifiers:
            user = self.find_user_by_identifier(identifier)
            
            if not user:
                results.append({
                    'identifier': identifier,
                    'status': 'not_found',
                    'message': f"User '{identifier}' not found in Polarion system"
                })
                continue
            
            user_entries = user_licenses.get(user.user_id.lower(), [])
            
            if not user_entries:
                results.append({
                    'identifier': identifier,
                    'user': user,
                    'status': 'no_license',
                    'message': f"{user.full_name} ({user.email}) - No license assigned"
                })
            else:
                license_types = [f"{entry.assignment_type} {entry.license_type}" for entry in user_entries]
                results.append({
                    'identifier': identifier,
                    'user': user,
                    'status': 'has_license',
                    'licenses': license_types,
                    'message': f"{user.full_name} ({user.email}) - Has {'; '.join(license_types)} license(s)"
                })
        
        return results
    
    def find_inactive_users_with_licenses(self) -> List[LicenseEntry]:
        """Find users with licenses who are not in the active user database"""
        inactive_entries = []
        
        for entry in self.license_entries:
            if entry.is_active:
                user_id_lower = entry.user_id.lower()
                if user_id_lower not in self.users:
                    inactive_entries.append(entry)
        
        return inactive_entries
    
    def find_available_slot(self, license_type: str, assignment_type: str) -> int:
        """Find the next available slot for a license type"""
        existing_indices = [
            entry.index for entry in self.license_entries
            if entry.license_type == license_type 
            and entry.assignment_type == assignment_type
            and entry.is_active
        ]
        
        if not existing_indices:
            return 1
        
        return max(existing_indices) + 1
    
    def add_user_license(self, user: User, license_type: str, assignment_type: str) -> bool:
        """Add a license for a user"""
        # Check if user already has a license
        user_licenses = self.build_combined_user_license_table()
        existing_licenses = user_licenses.get(user.user_id.lower(), [])
        
        if existing_licenses:
            logger.warning(f"User {user.user_id} already has licenses: {[f'{e.assignment_type} {e.license_type}' for e in existing_licenses]}")
            return False
        
        # Find available slot
        new_index = self.find_available_slot(license_type, assignment_type)
        
        # Create new license entry
        new_entry = LicenseEntry(
            license_type=license_type,
            assignment_type=assignment_type,
            index=new_index,
            user_id=user.user_id,
            line_number=0,  # Will be set when updating text
            is_active=True
        )
        
        self.license_entries.append(new_entry)
        
        # Record change
        change = LicenseChange(
            user_id=user.user_id,
            user_name=user.full_name,
            action='add',
            new_license=f"{assignment_type} {license_type}",
            line_added=f"{assignment_type.lower()}{license_type}User{new_index}={user.user_id}"
        )
        self.changes.append(change)
        
        logger.info(f"Added {assignment_type} {license_type} license for {user.user_id}")
        return True
    
    def remove_user_license(self, user_id: str, license_type: str, assignment_type: str) -> bool:
        """Remove a license for a user"""
        # Find the license entry to remove
        entry_to_remove = None
        for entry in self.license_entries:
            if (entry.user_id.lower() == user_id.lower() and 
                entry.license_type == license_type and 
                entry.assignment_type == assignment_type and 
                entry.is_active):
                entry_to_remove = entry
                break
        
        if not entry_to_remove:
            logger.warning(f"No active {assignment_type} {license_type} license found for user {user_id}")
            return False
        
        # Mark as inactive
        entry_to_remove.is_active = False
        
        # Record change
        user_name = self.users.get(user_id.lower(), User(user_id, user_id, '')).full_name
        change = LicenseChange(
            user_id=user_id,
            user_name=user_name,
            action='remove',
            old_license=f"{assignment_type} {license_type}",
            line_removed=f"{assignment_type.lower()}{license_type}User{entry_to_remove.index}={user_id}"
        )
        self.changes.append(change)
        
        logger.info(f"Removed {assignment_type} {license_type} license for {user_id}")
        return True
    
    def switch_user_license(self, user: User, old_license_type: str, old_assignment_type: str, 
                           new_license_type: str, new_assignment_type: str) -> bool:
        """Switch a user's license from one type to another"""
        # Remove old license
        if not self.remove_user_license(user.user_id, old_license_type, old_assignment_type):
            return False
        
        # Add new license
        if not self.add_user_license(user, new_license_type, new_assignment_type):
            return False
        
        # Update the change record to reflect it's a switch
        if self.changes:
            self.changes[-2].action = 'switch'  # The remove action
            self.changes[-1].action = 'switch'  # The add action
        
        logger.info(f"Switched {user.user_id} from {old_assignment_type} {old_license_type} to {new_assignment_type} {new_license_type}")
        return True
    
    def update_license_config_text(self) -> str:
        """Generate updated license configuration text"""
        lines = self.license_config_text.split('\n')
        updated_lines = lines.copy()
        
        # Sort license entries by category, assignment type, and index
        sorted_entries = sorted(
            self.license_entries,
            key=lambda x: (x.license_type, x.assignment_type, x.index)
        )
        
        # Group entries by category and assignment type
        grouped_entries = {}
        for entry in sorted_entries:
            key = (entry.license_type, entry.assignment_type)
            if key not in grouped_entries:
                grouped_entries[key] = []
            grouped_entries[key].append(entry)
        
        # Rebuild the configuration text
        new_lines = []
        current_category = None
        current_assignment_type = None
        
        for line in lines:
            line_stripped = line.strip()
            
            # Keep section headers
            if line_stripped.startswith('# ------------------------------- POLARION'):
                new_lines.append(line)
                for category in self.license_categories:
                    if category in line:
                        current_category = category
                        break
                continue
            
            # Keep assignment type headers
            if line_stripped.startswith('# NAMED USERS:'):
                new_lines.append(line)
                current_assignment_type = 'Named'
                continue
            elif line_stripped.startswith('# CONCURRENT USERS:'):
                new_lines.append(line)
                current_assignment_type = 'Concurrent'
                continue
            
            # Skip old license assignment lines (we'll add them back properly)
            if current_category and current_assignment_type and '=' in line_stripped:
                if re.match(r'(\w+User)(\d+)=(.+)', line_stripped.lstrip('#')):
                    continue
            
            # Keep other lines (comments, empty lines, etc.)
            new_lines.append(line)
        
        # Add license entries in proper order
        for (category, assignment_type), entries in grouped_entries.items():
            # Find the section for this category and assignment type
            section_start = -1
            section_end = -1
            
            for i, line in enumerate(new_lines):
                if f"POLARION {category}" in line:
                    section_start = i
                elif section_start != -1 and line.startswith('# -------------------------------'):
                    section_end = i
                    break
            
            if section_start != -1:
                # Find the assignment type subsection
                subsection_start = -1
                for i in range(section_start, len(new_lines)):
                    if f"# {assignment_type.upper()} USERS:" in new_lines[i]:
                        subsection_start = i + 1
                        break
                
                if subsection_start != -1:
                    # Insert license entries
                    for entry in entries:
                        if entry.is_active:
                            license_line = f"{assignment_type.lower()}{category}User{entry.index}={entry.user_id}"
                        else:
                            license_line = f"# {assignment_type.lower()}{category}User{entry.index}={entry.user_id} (removed)"
                        
                        new_lines.insert(subsection_start, license_line)
                        subsection_start += 1
        
        return '\n'.join(new_lines)
    
    def generate_change_summary(self) -> str:
        """Generate a summary of all changes made"""
        if not self.changes:
            return "No changes were made."
        
        summary = ["\n=== LICENSE CHANGES SUMMARY ===\n"]
        
        added_users = [c for c in self.changes if c.action == 'add']
        removed_users = [c for c in self.changes if c.action == 'remove']
        switched_users = [c for c in self.changes if c.action == 'switch']
        
        if added_users:
            summary.append("ADDED USERS:")
            for change in added_users:
                summary.append(f"  + {change.user_name} ({change.user_id}) - {change.new_license}")
                summary.append(f"    Line added: {change.line_added}")
            summary.append("")
        
        if removed_users:
            summary.append("REMOVED USERS:")
            for change in removed_users:
                summary.append(f"  - {change.user_name} ({change.user_id}) - {change.old_license}")
                summary.append(f"    Line removed: {change.line_removed}")
            summary.append("")
        
        if switched_users:
            summary.append("SWITCHED USERS:")
            # Group switch changes
            switch_groups = {}
            for change in switched_users:
                if change.user_id not in switch_groups:
                    switch_groups[change.user_id] = {'old': None, 'new': None}
                if change.old_license:
                    switch_groups[change.user_id]['old'] = change.old_license
                if change.new_license:
                    switch_groups[change.user_id]['new'] = change.new_license
            
            for user_id, licenses in switch_groups.items():
                user_name = next((c.user_name for c in switched_users if c.user_id == user_id), user_id)
                summary.append(f"  ~ {user_name} ({user_id}) - {licenses['old']} → {licenses['new']}")
            summary.append("")
        
        summary.append(f"Total changes: {len(self.changes)}")
        return '\n'.join(summary)
    
    def validate_changes(self) -> List[str]:
        """Validate proposed changes for potential issues"""
        errors = []
        
        # Check for duplicate active licenses per user
        user_licenses = self.build_combined_user_license_table()
        for user_id, entries in user_licenses.items():
            active_entries = [e for e in entries if e.is_active]
            if len(active_entries) > 1:
                errors.append(f"User {user_id} has multiple active licenses: {[f'{e.assignment_type} {e.license_type}' for e in active_entries]}")
        
        # Check for invalid license assignments
        for entry in self.license_entries:
            if entry.is_active and entry.user_id.lower() not in self.users:
                errors.append(f"Active license for non-existent user: {entry.user_id}")
        
        return errors
    
    def backup_original_config(self) -> str:
        """Create a backup of the original configuration"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"polarion_license_backup_{timestamp}.txt"
        
        try:
            with open(backup_filename, 'w', encoding='utf-8') as f:
                f.write(self.license_config_text)
            logger.info(f"Backup created: {backup_filename}")
            return backup_filename
        except Exception as e:
            logger.error(f"Failed to create backup: {e}")
            return ""

def main():
    """Main interactive interface"""
    print("=" * 60)
    print("POLARION LICENSE MANAGEMENT AUTOMATION TOOL")
    print("=" * 60)
    
    manager = PolarionLicenseManager()
    
    # Database connection setup
    print("\n1. DATABASE CONNECTION SETUP")
    print("-" * 30)
    
    use_database = input("Do you want to connect to Polarion database? (y/n): ").lower().strip()
    
    if use_database == 'y':
        host = input("Database host (default: localhost): ").strip() or "localhost"
        port = input("Database port (default: 5432): ").strip() or "5432"
        database = input("Database name: ").strip()
        username = input("Username: ").strip()
        password = getpass.getpass("Password: ")
        
        try:
            port = int(port)
        except ValueError:
            print("Invalid port number. Using default 5432.")
            port = 5432
        
        if not manager.connect_to_database(host, port, database, username, password):
            print("Failed to connect to database. Continuing without database access.")
        else:
            if not manager.fetch_active_users():
                print("Failed to fetch users from database. Continuing without user data.")
    
    # License configuration input
    print("\n2. LICENSE CONFIGURATION INPUT")
    print("-" * 30)
    
    config_source = input("Enter license configuration from (file/paste): ").lower().strip()
    
    if config_source == 'file':
        filename = input("Enter filename: ").strip()
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                config_text = f.read()
        except Exception as e:
            print(f"Error reading file: {e}")
            return
    else:
        print("Paste your license configuration text (press Ctrl+D or Ctrl+Z when done):")
        config_lines = []
        try:
            while True:
                line = input()
                config_lines.append(line)
        except (EOFError, KeyboardInterrupt):
            pass
        config_text = '\n'.join(config_lines)
    
    if not manager.parse_license_configuration(config_text):
        print("Failed to parse license configuration.")
        return
    
    # Create backup
    backup_file = manager.backup_original_config()
    if backup_file:
        print(f"Original configuration backed up to: {backup_file}")
    
    # Main menu loop
    while True:
        print("\n" + "=" * 60)
        print("MAIN MENU")
        print("=" * 60)
        print("1. Query user license status")
        print("2. List inactive users with licenses")
        print("3. Add user(s) to license")
        print("4. Remove user(s) from license")
        print("5. Switch user license type")
        print("6. Show current license summary")
        print("7. Apply changes and generate output")
        print("8. Exit")
        
        choice = input("\nSelect option (1-8): ").strip()
        
        if choice == '1':
            # Query user licenses
            print("\n--- QUERY USER LICENSE STATUS ---")
            identifiers_input = input("Enter user identifiers (comma-separated): ").strip()
            identifiers = [id.strip() for id in identifiers_input.split(',') if id.strip()]
            
            results = manager.query_user_licenses(identifiers)
            
            print("\nResults:")
            for result in results:
                print(f"  {result['message']}")
        
        elif choice == '2':
            # List inactive users
            print("\n--- INACTIVE USERS WITH LICENSES ---")
            inactive_entries = manager.find_inactive_users_with_licenses()
            
            if not inactive_entries:
                print("No inactive users with licenses found.")
            else:
                print(f"Found {len(inactive_entries)} inactive users with licenses:")
                for entry in inactive_entries:
                    print(f"  - {entry.user_id} - {entry.assignment_type} {entry.license_type}")
                
                remove_inactive = input("\nDo you want to remove these inactive users? (y/n): ").lower().strip()
                if remove_inactive == 'y':
                    for entry in inactive_entries:
                        manager.remove_user_license(entry.user_id, entry.license_type, entry.assignment_type)
                    print("Inactive users removed from licenses.")
        
        elif choice == '3':
            # Add users
            print("\n--- ADD USER(S) TO LICENSE ---")
            num_users = int(input("How many users to add? ").strip())
            
            for i in range(num_users):
                print(f"\nUser {i+1}:")
                identifier = input("Enter user identifier (name/email/ID): ").strip()
                user = manager.find_user_by_identifier(identifier)
                
                if not user:
                    print(f"User '{identifier}' not found. Skipping.")
                    continue
                
                print(f"Found user: {user.full_name} ({user.email})")
                
                print("Available license types:")
                for j, category in enumerate(manager.license_categories.keys(), 1):
                    print(f"  {j}. {category}")
                
                license_choice = int(input("Select license type (1-5): ").strip())
                license_type = list(manager.license_categories.keys())[license_choice - 1]
                
                print("Assignment type:")
                print("  1. Named")
                print("  2. Concurrent")
                assignment_choice = int(input("Select assignment type (1-2): ").strip())
                assignment_type = manager.assignment_types[assignment_choice - 1]
                
                if manager.add_user_license(user, license_type, assignment_type):
                    print(f"Added {assignment_type} {license_type} license for {user.user_id}")
                else:
                    print(f"Failed to add license for {user.user_id}")
        
        elif choice == '4':
            # Remove users
            print("\n--- REMOVE USER(S) FROM LICENSE ---")
            identifiers_input = input("Enter user identifiers to remove (comma-separated): ").strip()
            identifiers = [id.strip() for id in identifiers_input.split(',') if id.strip()]
            
            user_licenses = manager.build_combined_user_license_table()
            
            for identifier in identifiers:
                user = manager.find_user_by_identifier(identifier)
                if not user:
                    print(f"User '{identifier}' not found. Skipping.")
                    continue
                
                user_entries = user_licenses.get(user.user_id.lower(), [])
                if not user_entries:
                    print(f"User '{identifier}' has no licenses. Skipping.")
                    continue
                
                print(f"\nUser: {user.full_name} ({user.email})")
                print("Current licenses:")
                for j, entry in enumerate(user_entries, 1):
                    print(f"  {j}. {entry.assignment_type} {entry.license_type}")
                
                if len(user_entries) == 1:
                    entry = user_entries[0]
                    if manager.remove_user_license(user.user_id, entry.license_type, entry.assignment_type):
                        print(f"Removed {entry.assignment_type} {entry.license_type} license")
                else:
                    choice = int(input("Select license to remove (1-{}): ".format(len(user_entries))))
                    if 1 <= choice <= len(user_entries):
                        entry = user_entries[choice - 1]
                        if manager.remove_user_license(user.user_id, entry.license_type, entry.assignment_type):
                            print(f"Removed {entry.assignment_type} {entry.license_type} license")
        
        elif choice == '5':
            # Switch licenses
            print("\n--- SWITCH USER LICENSE TYPE ---")
            identifier = input("Enter user identifier: ").strip()
            user = manager.find_user_by_identifier(identifier)
            
            if not user:
                print(f"User '{identifier}' not found.")
                continue
            
            user_licenses = manager.build_combined_user_license_table()
            user_entries = user_licenses.get(user.user_id.lower(), [])
            
            if not user_entries:
                print(f"User '{identifier}' has no licenses to switch.")
                continue
            
            print(f"User: {user.full_name} ({user.email})")
            print("Current licenses:")
            for j, entry in enumerate(user_entries, 1):
                print(f"  {j}. {entry.assignment_type} {entry.license_type}")
            
            old_choice = int(input("Select license to switch from (1-{}): ".format(len(user_entries))))
            if not (1 <= old_choice <= len(user_entries)):
                continue
            
            old_entry = user_entries[old_choice - 1]
            
            print("New license type:")
            for j, category in enumerate(manager.license_categories.keys(), 1):
                print(f"  {j}. {category}")
            
            new_license_choice = int(input("Select new license type (1-5): ").strip())
            new_license_type = list(manager.license_categories.keys())[new_license_choice - 1]
            
            print("New assignment type:")
            print("  1. Named")
            print("  2. Concurrent")
            new_assignment_choice = int(input("Select new assignment type (1-2): ").strip())
            new_assignment_type = manager.assignment_types[new_assignment_choice - 1]
            
            if manager.switch_user_license(user, old_entry.license_type, old_entry.assignment_type, 
                                        new_license_type, new_assignment_type):
                print(f"Switched {user.user_id} from {old_entry.assignment_type} {old_entry.license_type} to {new_assignment_type} {new_license_type}")
        
        elif choice == '6':
            # Show current summary
            print("\n--- CURRENT LICENSE SUMMARY ---")
            user_licenses = manager.build_combined_user_license_table()
            
            print("Active Users with Licenses:")
            for user_id, entries in user_licenses.items():
                if entries:
                    user = manager.users.get(user_id, User(user_id, user_id, ''))
                    license_types = [f"{e.assignment_type} {e.license_type}" for e in entries if e.is_active]
                    if license_types:
                        print(f"  {user.full_name} ({user.email}) - {'; '.join(license_types)}")
            
            print("\nInactive Users with Licenses:")
            inactive_entries = manager.find_inactive_users_with_licenses()
            for entry in inactive_entries:
                print(f"  {entry.user_id} - {entry.assignment_type} {entry.license_type}")
        
        elif choice == '7':
            # Apply changes and generate output
            print("\n--- APPLY CHANGES AND GENERATE OUTPUT ---")
            
            if not manager.changes:
                print("No changes to apply.")
                continue
            
            # Validate changes
            errors = manager.validate_changes()
            if errors:
                print("Validation errors found:")
                for error in errors:
                    print(f"  - {error}")
                continue
            
            # Show change summary
            print(manager.generate_change_summary())
            
            confirm = input("\nApply these changes? (y/n): ").lower().strip()
            if confirm != 'y':
                print("Changes cancelled.")
                continue
            
            # Generate updated configuration
            updated_config = manager.update_license_config_text()
            
            # Save to file
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"polarion_license_updated_{timestamp}.txt"
            
            try:
                with open(output_filename, 'w', encoding='utf-8') as f:
                    f.write(updated_config)
                print(f"\nUpdated license configuration saved to: {output_filename}")
                
                # Also save change summary
                summary_filename = f"polarion_license_changes_{timestamp}.txt"
                with open(summary_filename, 'w', encoding='utf-8') as f:
                    f.write(manager.generate_change_summary())
                    f.write("\n\n=== UPDATED LICENSE CONFIGURATION ===\n\n")
                    f.write(updated_config)
                print(f"Complete change summary saved to: {summary_filename}")
                
            except Exception as e:
                print(f"Error saving files: {e}")
            
            # Clear changes after successful application
            manager.changes.clear()
        
        elif choice == '8':
            # Exit
            if manager.changes:
                print("Warning: You have unsaved changes!")
                save_changes = input("Save changes before exiting? (y/n): ").lower().strip()
                if save_changes == 'y':
                    # Apply the same logic as option 7
                    updated_config = manager.update_license_config_text()
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    output_filename = f"polarion_license_updated_{timestamp}.txt"
                    
                    try:
                        with open(output_filename, 'w', encoding='utf-8') as f:
                            f.write(updated_config)
                        print(f"Updated license configuration saved to: {output_filename}")
                    except Exception as e:
                        print(f"Error saving file: {e}")
            
            print("Exiting Polarion License Manager.")
            break
        
        else:
            print("Invalid option. Please select 1-8.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nProgram interrupted by user.")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        print(f"An error occurred: {e}")
        print("Check the log file for details.") 