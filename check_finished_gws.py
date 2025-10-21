#!/usr/bin/env python3

from fpl_email_generator import FPLEmailGenerator

def check_finished_gameweeks():
    """Check which gameweeks are actually finished"""
    print("Checking finished gameweeks...")
    
    generator = FPLEmailGenerator("626985")
    general_data = generator.get_general_data()
    
    if general_data:
        print("Detailed gameweek analysis:")
        for gw in general_data['events'][:8]:  # Show first 8 gameweeks
            print(f"\nGW{gw['id']} - {gw['name']}:")
            print(f"  is_current: {gw.get('is_current', False)}")
            print(f"  is_next: {gw.get('is_next', False)}")
            print(f"  finished: {gw.get('finished', False)}")
            print(f"  deadline_time: {gw.get('deadline_time', 'N/A')}")
            
            # Check if data_checked (indicates if gameweek data is finalized)
            if 'data_checked' in gw:
                print(f"  data_checked: {gw['data_checked']}")
        
        # Find most recent finished gameweek
        finished_gws = [gw for gw in general_data['events'] if gw.get('finished')]
        if finished_gws:
            latest_finished = max(finished_gws, key=lambda x: x['id'])
            print(f"\nMost recent finished gameweek: GW{latest_finished['id']}")
        else:
            print("\nNo finished gameweeks found!")
            
        # Check if GW4 has finalized data
        gw4 = next((gw for gw in general_data['events'] if gw['id'] == 4), None)
        if gw4:
            print(f"\nGW4 specific check:")
            print(f"  finished: {gw4.get('finished')}")
            print(f"  data_checked: {gw4.get('data_checked', 'N/A')}")
            
            # Sometimes finished gameweeks show as current until the next GW deadline
            # Let's also check if all matches are completed by looking at chip availability
            if not gw4.get('finished') and gw4.get('data_checked'):
                print("  -> GW4 data is checked but not marked as finished - might still be processing")

if __name__ == "__main__":
    check_finished_gameweeks()