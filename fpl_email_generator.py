import requests
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import time
from typing import Dict, List, Tuple
import os
from pathlib import Path

class FPLEmailGenerator:
    def __init__(self, mini_league_id: str):
        self.mini_league_id = mini_league_id
        self.base_url = "https://fantasy.premierleague.com/api"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        # Setup mini-league specific cache directory
        self.cache_dir = Path("fpl_cache") / f"league_{self.mini_league_id}"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
    def get_current_gameweek(self) -> int:
        """Get the current gameweek number"""
        try:
            response = self.session.get(f"{self.base_url}/bootstrap-static/")
            response.raise_for_status()
            data = response.json()
            
            for gw in data['events']:
                if gw['is_current']:
                    return gw['id']
            
            # If no current gameweek, get the next one
            for gw in data['events']:
                if gw['is_next']:
                    return gw['id'] - 1
                    
            return 1
        except Exception as e:
            print(f"Error getting current gameweek: {e}")
            return 1
    
    def get_general_data(self) -> Dict:
        """Get general FPL data including players and teams"""
        try:
            response = self.session.get(f"{self.base_url}/bootstrap-static/")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Error getting general data: {e}")
            return {}
    
    def get_mini_league_data(self) -> Dict:
        """Get mini league standings"""
        try:
            response = self.session.get(f"{self.base_url}/leagues-classic/{self.mini_league_id}/standings/")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Error getting mini league data: {e}")
            return {}
    
    def get_manager_team(self, manager_id: int, gameweek: int) -> Dict:
        """Get a manager's team for a specific gameweek"""
        try:
            response = self.session.get(f"{self.base_url}/entry/{manager_id}/event/{gameweek}/picks/")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Error getting manager {manager_id} team: {e}")
            return {}
    
    def get_manager_history(self, manager_id: int) -> Dict:
        """Get a manager's gameweek history"""
        try:
            response = self.session.get(f"{self.base_url}/entry/{manager_id}/history/")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Error getting manager {manager_id} history: {e}")
            return {}
    
    def calculate_ownership_data(self, target_gw_data: Dict, mini_league_data: Dict, target_gw: int) -> List[Dict]:
        """Calculate ownership data for mini league vs global for target gameweek"""
        players = {player['id']: player for player in target_gw_data['elements']}
        teams = {team['id']: team for team in target_gw_data['teams']}
        
        # Get all manager IDs from mini league
        manager_ids = [entry['entry'] for entry in mini_league_data['standings']['results']]
        
        # Count player ownership in mini league for target gameweek
        mini_league_ownership = {}
        total_managers = len(manager_ids)
        
        print(f"Analyzing {total_managers} managers for gameweek {target_gw}...")
        
        for i, manager_id in enumerate(manager_ids):
            print(f"Processing manager {i+1}/{total_managers}")
            team_data = self.get_manager_team(manager_id, target_gw)
            if team_data and 'picks' in team_data:
                for pick in team_data['picks']:
                    player_id = pick['element']
                    if player_id not in mini_league_ownership:
                        mini_league_ownership[player_id] = 0
                    mini_league_ownership[player_id] += 1
            time.sleep(0.1)  # Rate limiting
        
        # Calculate percentages and create comparison data
        ownership_data = []
        for player_id, count in mini_league_ownership.items():
            if player_id in players:
                player = players[player_id]
                team = teams[player['team']]
                
                mini_league_percentage = (count / total_managers) * 100
                global_percentage = float(player['selected_by_percent'])
                difference = mini_league_percentage - global_percentage
                
                ownership_data.append({
                    'player_name': player['web_name'],
                    'team_name': team['short_name'],
                    'position': self.get_position_name(player['element_type']),
                    'mini_league_ownership': mini_league_percentage,
                    'global_ownership': global_percentage,
                    'difference': difference,
                    'count': count
                })
        
        # Sort by mini league ownership percentage and return top 30
        ownership_data.sort(key=lambda x: x['mini_league_ownership'], reverse=True)
        return ownership_data[:30]
    
    def get_position_name(self, position_id: int) -> str:
        """Convert position ID to name"""
        positions = {1: 'GKP', 2: 'DEF', 3: 'MID', 4: 'FWD'}
        return positions.get(position_id, 'Unknown')
    
    def save_gameweek_cache(self, gameweek: int, data: Dict) -> None:
        """Save gameweek data to mini-league specific cache"""
        cache_file = self.cache_dir / f"gw_{gameweek}_data.json"
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'mini_league_id': self.mini_league_id,
                    'gameweek': gameweek,
                    'timestamp': datetime.now().isoformat(),
                    'data': data
                }, f, indent=2)
            print(f"Cached gameweek {gameweek} data for league {self.mini_league_id} to {cache_file}")
        except Exception as e:
            print(f"Error saving cache for league {self.mini_league_id}, gameweek {gameweek}: {e}")
    
    def load_gameweek_cache(self, gameweek: int) -> Dict:
        """Load gameweek data from mini-league specific cache"""
        cache_file = self.cache_dir / f"gw_{gameweek}_data.json"
        try:
            if cache_file.exists():
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cached_data = json.load(f)
                
                # Validate cache is for correct mini-league
                if cached_data.get('mini_league_id') != self.mini_league_id:
                    print(f"Warning: Cache file for gameweek {gameweek} is for different league")
                    return {}
                
                print(f"Loaded gameweek {gameweek} data for league {self.mini_league_id} from cache")
                return cached_data.get('data', {})
        except Exception as e:
            print(f"Error loading cache for league {self.mini_league_id}, gameweek {gameweek}: {e}")
        return {}
    
    def is_gameweek_cached(self, gameweek: int) -> bool:
        """Check if gameweek data is cached for this mini-league"""
        cache_file = self.cache_dir / f"gw_{gameweek}_data.json"
        if not cache_file.exists():
            return False
        
        # Validate cache is for correct mini-league
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                cached_data = json.load(f)
            return cached_data.get('mini_league_id') == self.mini_league_id
        except:
            return False
    
    def ensure_previous_gameweek_cached(self, current_gw: int) -> None:
        """Ensure previous gameweek data is cached for this mini-league"""
        if current_gw > 1:
            previous_gw = current_gw - 1
            if not self.is_gameweek_cached(previous_gw):
                print(f"Warning: Previous gameweek {previous_gw} data not found in cache for league {self.mini_league_id}.")
                print("This is normal for the first run. Transfer data will be available from next gameweek.")
    
    def cache_current_gameweek_manually(self) -> None:
        """Manually cache current gameweek data for this mini-league - useful for first-time setup"""
        current_gw = self.get_current_gameweek()
        general_data = self.get_general_data()
        if general_data:
            self.save_gameweek_cache(current_gw, general_data)
            print(f"Manually cached gameweek {current_gw} data for league {self.mini_league_id}")
        else:
            print(f"Failed to get data for manual caching for league {self.mini_league_id}")
    
    def get_previous_gameweek_data(self, previous_gw: int) -> Dict:
        """Get data for previous gameweek from mini-league specific cache"""
        if self.is_gameweek_cached(previous_gw):
            cached_data = self.load_gameweek_cache(previous_gw)
            if cached_data:
                return cached_data
        
        print(f"No cached data found for gameweek {previous_gw} in league {self.mini_league_id}")
        return {}
    
    def get_gameweek_summary(self, target_gw_data: Dict, mini_league_data: Dict, target_gw: int) -> Dict:
        """Get comprehensive gameweek summary for the target gameweek"""
        players = {player['id']: player for player in target_gw_data['elements']}
        teams = {team['id']: team for team in target_gw_data['teams']}
        
        # Most net transferred in/out players for this gameweek
        most_net_transferred_in = sorted(target_gw_data['elements'], 
                                       key=lambda x: x.get('transfers_in_event', 0) - x.get('transfers_out_event', 0), reverse=True)[:5]
        most_net_transferred_out = sorted(target_gw_data['elements'], 
                                        key=lambda x: x.get('transfers_in_event', 0) - x.get('transfers_out_event', 0))[:5]
        
        # Biggest price changes - prioritize recent gameweek changes, then season changes
        # First get players with recent price changes (cost_change_event != 0)
        recent_price_rises = [p for p in target_gw_data['elements'] if p.get('cost_change_event', 0) > 0]
        recent_price_drops = [p for p in target_gw_data['elements'] if p.get('cost_change_event', 0) < 0]
        
        # Sort recent changes by magnitude
        recent_price_rises.sort(key=lambda x: x.get('cost_change_event', 0), reverse=True)
        recent_price_drops.sort(key=lambda x: x.get('cost_change_event', 0))
        
        # If we need more players, add those with biggest season changes (excluding those already included)
        all_rises = sorted(target_gw_data['elements'], 
                          key=lambda x: x.get('cost_change_start', 0), reverse=True)
        all_drops = sorted(target_gw_data['elements'], 
                          key=lambda x: x.get('cost_change_start', 0))
        
        # Combine recent + season changes, avoiding duplicates
        recent_rise_ids = {p['id'] for p in recent_price_rises}
        recent_drop_ids = {p['id'] for p in recent_price_drops}
        
        biggest_price_rises = recent_price_rises[:]
        for player in all_rises:
            if len(biggest_price_rises) >= 9:
                break
            if player['id'] not in recent_rise_ids and player.get('cost_change_start', 0) > 0:
                biggest_price_rises.append(player)
        
        biggest_price_drops = recent_price_drops[:]
        for player in all_drops:
            if len(biggest_price_drops) >= 9:
                break
            if player['id'] not in recent_drop_ids and player.get('cost_change_start', 0) < 0:
                biggest_price_drops.append(player)
        
        # Top point scorers this gameweek
        top_scorers = sorted(target_gw_data['elements'], 
                           key=lambda x: x.get('event_points', 0), reverse=True)[:10]
        
        # Most owned players globally for this gameweek
        most_owned = sorted(target_gw_data['elements'], 
                          key=lambda x: float(x.get('selected_by_percent', 0)), reverse=True)[:10]
        
        # Get mini league manager performance for target gameweek
        manager_performance = []
        
        # Create a mapping of manager ID to mini-league rank from standings
        mini_league_ranks = {}
        for rank, entry in enumerate(mini_league_data['standings']['results'], 1):
            mini_league_ranks[entry['entry']] = rank
        
        manager_entries = [(entry['entry'], entry['entry_name'], entry['player_name']) 
                          for entry in mini_league_data['standings']['results']]
        
        print(f"Getting manager performance data for gameweek {target_gw}...")
        for entry_id, team_name, player_name in manager_entries[:50]:  # Cap at 50 managers
            history = self.get_manager_history(entry_id)
            team_data = self.get_manager_team(entry_id, target_gw)
            
            if history and 'current' in history:
                target_gw_data_manager = None
                for gw_data in history['current']:
                    if gw_data['event'] == target_gw:
                        target_gw_data_manager = gw_data
                        break
                
                if target_gw_data_manager:
                    # Get captain information
                    captain_name = "None"
                    chips_used = "None"
                    transfers_made = target_gw_data_manager.get('event_transfers', 0)
                    
                    if team_data and 'picks' in team_data:
                        captain_pick = next((pick for pick in team_data['picks'] if pick['is_captain']), None)
                        if captain_pick:
                            captain_name = self.get_player_name(captain_pick['element'], players)
                    
                    # Get chips used (if available in the data)
                    if 'active_chip' in team_data and team_data['active_chip']:
                        chips_used = team_data['active_chip'].replace('_', ' ').title()
                    
                    manager_performance.append({
                        'team_name': team_name,
                        'player_name': player_name,
                        'gw_points': target_gw_data_manager['points'],
                        'total_points': target_gw_data_manager['total_points'],
                        'mini_league_rank': mini_league_ranks.get(entry_id, 'N/A'),
                        'captain': captain_name,
                        'chips_used': chips_used,
                        'transfers_made': transfers_made
                    })
            time.sleep(0.1)
        
        return {
            'most_net_transferred_in': most_net_transferred_in,
            'most_net_transferred_out': most_net_transferred_out,
            'biggest_price_rises': biggest_price_rises,
            'biggest_price_drops': biggest_price_drops,
            'top_scorers': top_scorers,
            'most_owned': most_owned,
            'manager_performance': sorted(manager_performance, key=lambda x: x['gw_points'], reverse=True),
            'target_gw': target_gw
        }
    
    def generate_html_email(self, ownership_data: List[Dict], summary_data: Dict, 
                           pivotal_data: Dict, captaincy_data: List[Dict], target_gw: int, league_name: str) -> str:
        """Generate HTML email template"""
        
        html_template = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>FPL Gameweek {target_gw} Summary - {league_name}</title>
            <style>
                body {{
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    line-height: 1.6;
                    margin: 0;
                    padding: 20px;
                    background-color: #f5f5f5;
                }}
                .container {{
                    max-width: 800px;
                    margin: 0 auto;
                    background-color: white;
                    border-radius: 10px;
                    box-shadow: 0 0 20px rgba(0,0,0,0.1);
                    overflow: hidden;
                }}
                .header {{
                    background: linear-gradient(135deg, #37003c, #00ff87);
                    color: white;
                    padding: 30px;
                    text-align: center;
                }}
                .header h1 {{
                    margin: 0;
                    font-size: 2.5em;
                    font-weight: bold;
                }}
                .header p {{
                    margin: 10px 0 0 0;
                    font-size: 1.2em;
                    opacity: 0.9;
                }}
                .section {{
                    padding: 30px;
                    border-bottom: 1px solid #eee;
                }}
                .section:last-child {{
                    border-bottom: none;
                }}
                .section-title {{
                    color: #37003c;
                    font-size: 1.8em;
                    margin-bottom: 20px;
                    border-bottom: 3px solid #00ff87;
                    padding-bottom: 10px;
                }}
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin-top: 15px;
                }}
                th, td {{
                    padding: 12px;
                    text-align: left;
                    border-bottom: 1px solid #ddd;
                }}
                th {{
                    background-color: #37003c;
                    color: white;
                    font-weight: bold;
                }}
                tr:nth-child(even) {{
                    background-color: #f8f9fa;
                }}
                tr:hover {{
                    background-color: #e9ecef;
                }}
                .positive {{
                    color: #28a745;
                    font-weight: bold;
                }}
                .negative {{
                    color: #dc3545;
                    font-weight: bold;
                }}
                .neutral {{
                    color: #6c757d;
                }}
                .stats-grid {{
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                    gap: 20px;
                    margin-top: 20px;
                }}
                .stat-card {{
                    background: #f8f9fa;
                    padding: 20px;
                    border-radius: 8px;
                    border-left: 4px solid #00ff87;
                }}
                .stat-number {{
                    font-size: 2em;
                    font-weight: bold;
                    color: #37003c;
                }}
                .stat-label {{
                    color: #6c757d;
                    font-size: 0.9em;
                }}
                .footer {{
                    background-color: #37003c;
                    color: white;
                    text-align: center;
                    padding: 20px;
                }}
                .player-list {{
                    columns: 2;
                    column-gap: 30px;
                }}
                .player-item {{
                    break-inside: avoid;
                    margin-bottom: 10px;
                    padding: 8px;
                    background: #f8f9fa;
                    border-radius: 5px;
                }}
                .captaincy-grid {{
                    display: grid;
                    grid-template-columns: repeat(4, 1fr);
                    gap: 15px;
                    margin-top: 20px;
                }}
                .captain-card {{
                    text-align: center;
                    padding: 15px 10px;
                    background: #f8f9fa;
                    border-radius: 8px;
                    border: 1px solid #e9ecef;
                }}
                .captain-name {{
                    font-weight: bold;
                    color: #37003c;
                    margin-bottom: 5px;
                }}
                .captain-percentage {{
                    font-size: 1.1em;
                    color: #00ff87;
                    font-weight: bold;
                }}
                .captain-points {{
                    font-size: 0.9em;
                    color: #6c757d;
                    margin-top: 5px;
                }}
                @media (max-width: 768px) {{
                    .captaincy-grid {{
                        grid-template-columns: repeat(2, 1fr);
                    }}
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>⚽ FPL GAMEWEEK {target_gw}</h1>
                    <p>{league_name} - Weekly Summary</p>
                    <p style="font-size: 1em; margin-top: 15px;">{datetime.now().strftime('%B %d, %Y')}</p>
                </div>
        """
        
        # Top Scorers Section
        html_template += f"""
                <div class="section">
                    <h2 class="section-title">🏆 Top Point Scorers (GW{target_gw})</h2>
                    <table>
                        <thead>
                            <tr>
                                <th>Player</th>
                                <th>Team</th>
                                <th>Position</th>
                                <th>Points</th>
                            </tr>
                        </thead>
                        <tbody>
        """
        
        for player in summary_data['top_scorers'][:10]:
            html_template += f"""
                            <tr>
                                <td>{player['web_name']}</td>
                                <td>{self.get_team_name(player['team'])}</td>
                                <td>{self.get_position_name(player['element_type'])}</td>
                                <td><strong>{player['event_points']}</strong></td>
                            </tr>
            """
        
        html_template += """
                        </tbody>
                    </table>
                </div>
        """
        
        # Most Transferred Players Section
        html_template += f"""
                <div class="section">
                    <h2 class="section-title">🔄 Top Net Transfers (GW{target_gw})</h2>
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 30px;">
                        <div>
                            <h3 style="color: #28a745;">Most Transferred IN (Net)</h3>
                            <div class="player-list">
        """
        
        for player in summary_data['most_net_transferred_in'][:5]:
            # Calculate percentage change: (current - (current - gw_transfers)) / (current - gw_transfers)
            current_ownership = float(player.get('selected_by_percent', 0))
            gw_transfers = (player.get('transfers_in_event', 0) - player.get('transfers_out_event', 0)) / 10000000 * 100
            previous_ownership = max(0.01, current_ownership - gw_transfers)
            pct_change = (gw_transfers / previous_ownership) * 100
            net_transfers = player.get('transfers_in_event', 0) - player.get('transfers_out_event', 0)
            
            html_template += f"""
                                <div class="player-item">
                                    <strong>{player['web_name']}</strong> ({self.get_team_name(player['team'])})<br>
                                    <span class="positive">+{net_transfers:,}</span>
                                    <span class="positive" style="font-size: 0.9em; margin-left: 5px;">(+{pct_change:.1f}%)</span>
                                </div>
            """
        
        html_template += """
                            </div>
                        </div>
                        <div>
                            <h3 style="color: #dc3545;">Most Transferred OUT (Net)</h3>
                            <div class="player-list">
        """
        
        for player in summary_data['most_net_transferred_out'][:5]:
            # Calculate percentage change: (current - (current - gw_transfers)) / (current - gw_transfers)
            current_ownership = float(player.get('selected_by_percent', 0))
            gw_transfers = (player.get('transfers_in_event', 0) - player.get('transfers_out_event', 0)) / 10000000 * 100
            previous_ownership = max(0.01, current_ownership - gw_transfers)
            pct_change = (gw_transfers / previous_ownership) * 100
            net_transfers = player.get('transfers_in_event', 0) - player.get('transfers_out_event', 0)
            
            html_template += f"""
                                <div class="player-item">
                                    <strong>{player['web_name']}</strong> ({self.get_team_name(player['team'])})<br>
                                    <span class="negative">{net_transfers:,}</span>
                                    <span class="negative" style="font-size: 0.9em; margin-left: 5px;">({pct_change:.1f}%)</span>
                                </div>
            """
        
        html_template += """
                            </div>
                        </div>
                    </div>
                </div>
        """
        
        # Price Changes Section
        html_template += f"""
                <div class="section">
                    <h2 class="section-title">💰 Biggest Price Changes (GW{target_gw})</h2>
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 30px;">
                        <div>
                            <h3 style="color: #28a745;">Price Rises</h3>
                            <div class="player-list">
        """
        
        for player in summary_data['biggest_price_rises'][:9]:
            # Show price changes - prioritize recent changes over season changes
            current_price = player['now_cost'] / 10
            recent_change = player.get('cost_change_event', 0) / 10
            season_change = player.get('cost_change_start', 0) / 10
            
            # If there's a recent change, show that; otherwise show season change
            if recent_change != 0:
                start_price = current_price - recent_change
                change_indicator = "🆕" if recent_change != 0 else ""
                html_template += f"""
                                    <div class="player-item">
                                        <strong>{player['web_name']}</strong> ({self.get_team_name(player['team'])}) {change_indicator}<br>
                                        <span class="positive">£{start_price:.1f}m → £{current_price:.1f}m</span>
                                    </div>
                """
            elif season_change > 0:
                season_start_price = current_price - season_change
                html_template += f"""
                                    <div class="player-item">
                                        <strong>{player['web_name']}</strong> ({self.get_team_name(player['team'])})<br>
                                        <span class="positive">£{season_start_price:.1f}m → £{current_price:.1f}m (season)</span>
                                    </div>
                """
        
        html_template += """
                            </div>
                        </div>
                        <div>
                            <h3 style="color: #dc3545;">Price Drops</h3>
                            <div class="player-list">
        """
        
        for player in summary_data['biggest_price_drops'][:9]:
            # Show price changes - prioritize recent changes over season changes
            current_price = player['now_cost'] / 10
            recent_change = player.get('cost_change_event', 0) / 10
            season_change = player.get('cost_change_start', 0) / 10
            
            # If there's a recent change, show that; otherwise show season change
            if recent_change != 0:
                start_price = current_price - recent_change
                change_indicator = "🆕" if recent_change != 0 else ""
                html_template += f"""
                                    <div class="player-item">
                                        <strong>{player['web_name']}</strong> ({self.get_team_name(player['team'])}) {change_indicator}<br>
                                        <span class="negative">£{start_price:.1f}m → £{current_price:.1f}m</span>
                                    </div>
                """
            elif season_change < 0:
                season_start_price = current_price - season_change
                html_template += f"""
                                    <div class="player-item">
                                        <strong>{player['web_name']}</strong> ({self.get_team_name(player['team'])})<br>
                                        <span class="negative">£{season_start_price:.1f}m → £{current_price:.1f}m (season)</span>
                                    </div>
                """
        
        html_template += """
                            </div>
                        </div>
                    </div>
                </div>
        """
        
        # Mini League Performance Section
        if summary_data['manager_performance']:
            html_template += f"""
                    <div class="section">
                        <h2 class="section-title">📊 {league_name} Performance (GW{target_gw})</h2>
                        <table>
                            <thead>
                                <tr>
                                    <th>Manager</th>
                                    <th>Team Name</th>
                                    <th>GW Points</th>
                                    <th>Total Points</th>
                                    <th>League Rank</th>
                                    <th>Captain</th>
                                    <th>Chips Used</th>
                                    <th>Transfers</th>
                                </tr>
                            </thead>
                            <tbody>
            """
            
            for manager in summary_data['manager_performance']:
                html_template += f"""
                                <tr>
                                    <td>{manager['player_name']}</td>
                                    <td>{manager['team_name']}</td>
                                    <td><strong>{manager['gw_points']}</strong></td>
                                    <td>{manager['total_points']:,}</td>
                                    <td>{manager['mini_league_rank']}</td>
                                    <td>{manager['captain']}</td>
                                    <td>{manager['chips_used']}</td>
                                    <td>{manager['transfers_made']}</td>
                                </tr>
                """
            
            html_template += """
                            </tbody>
                        </table>
                    </div>
            """
        
        # Captaincy Analysis Section
        if captaincy_data:
            html_template += f"""
                    <div class="section">
                        <h2 class="section-title">👑 Captaincy Choices (GW{target_gw})</h2>
                        <p style="margin-bottom: 20px; color: #6c757d;">
                            Captain selections across all teams in the mini league.
                        </p>
                        
                        <div class="captaincy-grid">
            """
            
            for captain in captaincy_data:
                html_template += f"""
                            <div class="captain-card">
                                <div class="captain-name">{captain['player_name']}</div>
                                <div class="captain-percentage">{captain['percentage']:.0f}%</div>
                                <div class="captain-points">{captain['points']} pts • {captain['team_name']}</div>
                            </div>
                """
            
            html_template += """
                        </div>
                    </div>
            """
        
        # Pivotal Players Section
        if pivotal_data['all_pivotal']:
            html_template += f"""
                    <div class="section">
                        <h2 class="section-title">⚡ Pivotal Players (GW{target_gw})</h2>
                        <p style="margin-bottom: 20px; color: #6c757d;">
                            Players who caused the biggest rank swings based on differential ownership and captaincy within the mini league.
                        </p>
                        
                        <h3 style="color: #28a745; margin-bottom: 15px;">🚀 Game Changers (Positive Impact)</h3>
                        <table>
                            <thead>
                                <tr>
                                    <th>Player</th>
                                    <th>Team</th>
                                    <th>Points</th>
                                    <th>Ownership</th>
                                    <th>Captain %</th>
                                    <th>Impact Score</th>
                                </tr>
                            </thead>
                            <tbody>
            """
            
            for player in pivotal_data['positive_impact'][:8]:
                html_template += f"""
                                <tr>
                                    <td><strong>{player['player_name']}</strong> ({player['position']})</td>
                                    <td>{player['team_name']}</td>
                                    <td><strong>{player['points']}</strong></td>
                                    <td>{player['ownership_count']}/{pivotal_data['total_managers']} ({player['ownership_percentage']:.0f}%)</td>
                                    <td>{player['captain_percentage']:.0f}%</td>
                                    <td class="positive">{player['impact_score']:.1f}</td>
                                </tr>
                """
            
            html_template += """
                            </tbody>
                        </table>
            """
            
            # Add negative impact section if there are players with negative points
            if pivotal_data['negative_impact']:
                html_template += f"""
                        <h3 style="color: #dc3545; margin-top: 30px; margin-bottom: 15px;">📉 Rank Killers (Negative Impact)</h3>
                        <table>
                            <thead>
                                <tr>
                                    <th>Player</th>
                                    <th>Team</th>
                                    <th>Points</th>
                                    <th>Ownership</th>
                                    <th>Captain %</th>
                                    <th>Impact Score</th>
                                </tr>
                            </thead>
                            <tbody>
                """
                
                for player in pivotal_data['negative_impact'][:5]:
                    html_template += f"""
                                    <tr>
                                        <td><strong>{player['player_name']}</strong> ({player['position']})</td>
                                        <td>{player['team_name']}</td>
                                        <td class="negative"><strong>{player['points']}</strong></td>
                                        <td>{player['ownership_count']}/{pivotal_data['total_managers']} ({player['ownership_percentage']:.0f}%)</td>
                                        <td>{player['captain_percentage']:.0f}%</td>
                                        <td class="negative">{player['impact_score']:.1f}</td>
                                    </tr>
                    """
                
                html_template += """
                                </tbody>
                            </table>
                """
            
            html_template += """
                    </div>
            """
        
        # Ownership Comparison Section
        html_template += f"""
                <div class="section">
                    <h2 class="section-title">👥 Ownership Analysis - {league_name} vs Global</h2>
                    <p style="margin-bottom: 20px; color: #6c757d;">
                        Comparing player ownership in your mini league against global ownership percentages.
                    </p>
                    <table>
                        <thead>
                            <tr>
                                <th>Player</th>
                                <th>Team</th>
                                <th>Position</th>
                                <th>Mini League %</th>
                                <th>Global %</th>
                                <th>Difference</th>
                            </tr>
                        </thead>
                        <tbody>
        """
        
        for player_data in ownership_data[:20]:
            diff_class = "positive" if player_data['difference'] > 0 else "negative" if player_data['difference'] < 0 else "neutral"
            diff_sign = "+" if player_data['difference'] > 0 else ""
            
            html_template += f"""
                            <tr>
                                <td><strong>{player_data['player_name']}</strong></td>
                                <td>{player_data['team_name']}</td>
                                <td>{player_data['position']}</td>
                                <td>{player_data['mini_league_ownership']:.1f}%</td>
                                <td>{player_data['global_ownership']:.1f}%</td>
                                <td class="{diff_class}">{diff_sign}{player_data['difference']:.1f}%</td>
                            </tr>
            """
        
        html_template += """
                        </tbody>
                    </table>
                </div>
        """
        
        # Footer
        html_template += f"""
                <div class="footer">
                    <p>Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}</p>
                    <p>Data from Fantasy Premier League API</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return html_template
    
    def get_team_name(self, team_id: int) -> str:
        """Helper method to get team name - will be populated with general data"""
        # This will be updated when we have general data available
        return f"Team {team_id}"
    
    def save_email_template(self, html_content: str, filename: str = None) -> str:
        """Save HTML email template to file"""
        if filename is None:
            current_gw = self.get_current_gameweek()
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            # Create gameweek subdirectory
            gw_dir = Path(f"gw{current_gw}")
            gw_dir.mkdir(exist_ok=True)
            
            filename = gw_dir / f"fpl_gw{current_gw}_league{self.mini_league_id}_summary_{timestamp}.html"
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return str(filename)
    
    def generate_complete_report(self) -> str:
        """Generate complete FPL report and save as HTML"""
        print("Starting FPL report generation...")
        
        # Get current gameweek and determine which gameweek to report on
        current_gw = self.get_current_gameweek()
        print(f"Current gameweek: {current_gw}")
        
        # Get general data to check which gameweeks are finished
        general_data = self.get_general_data()
        if not general_data:
            raise Exception("Failed to get general FPL data")
        
        # Find the target gameweek to report on
        # Priority: Current gameweek if finished, otherwise check if current gameweek has data
        target_gw = 1  # Default to GW1
        
        current_gw_info = next((gw for gw in general_data['events'] if gw['is_current']), None)
        
        if current_gw_info:
            current_gw_id = current_gw_info['id']
            
            if current_gw_info['finished']:
                # Current gameweek is finished, report on it
                target_gw = current_gw_id
                print(f"Current gameweek {current_gw_id} is finished")
            else:
                # Current gameweek is not marked finished
                # Check if current gameweek has player data (points) available
                has_current_gw_data = any(player.get('event_points', 0) > 0 for player in general_data.get('elements', []))
                
                if has_current_gw_data:
                    # Current gameweek has data but not marked finished - report on it anyway
                    target_gw = current_gw_id
                    print(f"Current gameweek {current_gw_id} has data but not marked finished - using it")
                else:
                    # Current gameweek is active with no data, report on previous gameweek
                    target_gw = max(1, current_gw_id - 1)
                    print(f"Current gameweek {current_gw_id} is active with no data - using previous GW{target_gw}")
        else:
            # Fallback: find the most recent finished gameweek
            for gw in general_data['events']:
                if gw['finished']:
                    target_gw = max(target_gw, gw['id'])
        
        print(f"Generating report for gameweek: {target_gw} (most recent finished gameweek)")
        
        # Cache the current gameweek data for future use
        if not self.is_gameweek_cached(current_gw):
            print(f"Caching gameweek {current_gw} data...")
            self.save_gameweek_cache(current_gw, general_data)
        
        # Get target gameweek data (the gameweek we want to report on)
        # If target gameweek is cached and finished, use cached data for consistency
        # Otherwise use live API data
        if self.is_gameweek_cached(target_gw):
            # Check if the cached gameweek is finished
            cached_data = self.load_gameweek_cache(target_gw)
            if cached_data:
                # Check if this gameweek was finished when cached
                gw_finished = False
                for gw in cached_data.get('events', []):
                    if gw['id'] == target_gw and gw['finished']:
                        gw_finished = True
                        break
                
                if gw_finished:
                    print(f"Using cached data for finished gameweek {target_gw}")
                    target_gw_data = cached_data
                else:
                    print(f"Gameweek {target_gw} was not finished when cached, using live data")
                    target_gw_data = general_data
            else:
                print(f"Failed to load cached data for gameweek {target_gw}, using live data")
                target_gw_data = general_data
        else:
            print(f"No cached data for gameweek {target_gw}, using live data")
            target_gw_data = general_data
        
        print("Fetching mini league data...")
        mini_league_data = self.get_mini_league_data()
        if not mini_league_data:
            raise Exception("Failed to get mini league data")
        
        league_name = mini_league_data['league']['name']
        print(f"League: {league_name}")
        
        # Update team name helper with target gameweek data
        self.teams = {team['id']: team['short_name'] for team in target_gw_data.get('teams', general_data['teams'])}
        
        print("Calculating ownership data...")
        ownership_data = self.calculate_ownership_data(target_gw_data, mini_league_data, target_gw)
        
        print("Getting gameweek summary...")
        summary_data = self.get_gameweek_summary(target_gw_data, mini_league_data, target_gw)
        
        print("Calculating pivotal players...")
        pivotal_data = self.calculate_pivotal_players(target_gw_data, mini_league_data, target_gw)
        
        print("Calculating captaincy statistics...")
        captaincy_data = self.calculate_captaincy_stats(target_gw_data, mini_league_data, target_gw)
        
        print("Generating HTML email...")
        html_content = self.generate_html_email(ownership_data, summary_data, pivotal_data, captaincy_data, target_gw, league_name)
        
        print("Saving email template...")
        # Create filename with target gameweek
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        gw_dir = Path(f"gw{target_gw}")
        gw_dir.mkdir(exist_ok=True)
        filename = gw_dir / f"fpl_gw{target_gw}_league{self.mini_league_id}_summary_{timestamp}.html"
        filename = self.save_email_template(html_content, str(filename))
        
        print(f"Report generated successfully! Saved as: {filename}")
        return filename
    
    def calculate_pivotal_players(self, target_gw_data: Dict, mini_league_data: Dict, target_gw: int) -> Dict:
        """Calculate pivotal players who caused biggest rank swings in mini league"""
        players = {player['id']: player for player in target_gw_data['elements']}
        manager_ids = [entry['entry'] for entry in mini_league_data['standings']['results']]
        
        # Get ownership and captaincy data for each player
        player_impact = {}
        manager_teams = {}
        
        print(f"Analyzing pivotal players for gameweek {target_gw}...")
        
        # Collect team data for all managers
        for manager_id in manager_ids:
            team_data = self.get_manager_team(manager_id, target_gw)
            if team_data and 'picks' in team_data:
                manager_teams[manager_id] = {
                    'picks': {pick['element']: pick for pick in team_data['picks']},
                    'captain': next((pick['element'] for pick in team_data['picks'] if pick['is_captain']), None),
                    'vice_captain': next((pick['element'] for pick in team_data['picks'] if pick['is_vice_captain']), None)
                }
            time.sleep(0.05)  # Rate limiting
        
        # Calculate impact for each player
        for player_id, player in players.items():
            if player.get('event_points', 0) == 0:
                continue  # Skip players with 0 points
            
            owners = []
            captainers = []
            
            # Check ownership and captaincy across mini league
            for manager_id, team_info in manager_teams.items():
                if player_id in team_info['picks']:
                    owners.append(manager_id)
                    
                    # Check if captained (including vice-captain if captain didn't play)
                    if team_info['captain'] == player_id:
                        captainers.append(manager_id)
                    elif (team_info['vice_captain'] == player_id and 
                          team_info['captain'] in players and 
                          players[team_info['captain']].get('minutes', 0) == 0):
                        captainers.append(manager_id)  # Vice became captain
            
            ownership_count = len(owners)
            captain_count = len(captainers)
            total_managers = len(manager_ids)
            
            if ownership_count == 0:
                continue
                
            ownership_percentage = (ownership_count / total_managers) * 100
            captain_percentage = (captain_count / total_managers) * 100 if captain_count > 0 else 0
            
            # Calculate differential impact
            # Players owned by everyone (90%+) have minimal impact
            # Players owned by few have high impact potential
            base_points = player.get('event_points', 0)
            
            # Calculate points gained/lost by ownership differential
            owners_gained = ownership_count * base_points
            non_owners_lost = (total_managers - ownership_count) * base_points
            
            # Add captain bonus impact
            captain_bonus = captain_count * base_points  # Additional points from captaincy
            
            # Calculate differential impact score
            # Higher score = more pivotal (either positive or negative)
            ownership_differential = abs(50 - ownership_percentage)  # Distance from 50% ownership
            impact_score = (base_points * ownership_differential * (1 + captain_percentage/100)) / 100
            
            player_impact[player_id] = {
                'player_name': player['web_name'],
                'team_name': self.get_team_name(player['team']),
                'position': self.get_position_name(player['element_type']),
                'points': base_points,
                'ownership_count': ownership_count,
                'ownership_percentage': ownership_percentage,
                'captain_count': captain_count,
                'captain_percentage': captain_percentage,
                'impact_score': impact_score,
                'owners_gained': owners_gained,
                'non_owners_missed': non_owners_lost,
                'captain_bonus': captain_bonus
            }
        
        # Sort by impact score to find most pivotal players
        pivotal_players = sorted(player_impact.values(), 
                               key=lambda x: x['impact_score'], reverse=True)
        
        # Separate into positive and negative impact
        positive_impact = [p for p in pivotal_players if p['points'] > 0][:10]
        negative_impact = sorted([p for p in pivotal_players if p['points'] < 0], 
                               key=lambda x: x['points'])[:10]
        
        return {
            'positive_impact': positive_impact,
            'negative_impact': negative_impact,
            'all_pivotal': pivotal_players[:20],
            'total_managers': len(manager_ids)
        }

    def calculate_captaincy_stats(self, target_gw_data: Dict, mini_league_data: Dict, target_gw: int) -> List[Dict]:
        """Calculate captaincy choices across the mini league"""
        players = {player['id']: player for player in target_gw_data['elements']}
        manager_ids = [entry['entry'] for entry in mini_league_data['standings']['results']]
        
        captaincy_count = {}
        total_managers = len(manager_ids)
        successful_teams = 0  # Count teams where we successfully got data
        
        print(f"Analyzing captaincy choices for gameweek {target_gw}...")
        
        # Collect captaincy data for all managers
        for manager_id in manager_ids:
            team_data = self.get_manager_team(manager_id, target_gw)
            if team_data and 'picks' in team_data:
                successful_teams += 1
                
                # Find captain (show actual captain choice, not effective captain after substitutions)
                captain_pick = next((pick for pick in team_data['picks'] if pick['is_captain']), None)
                
                if captain_pick:
                    captain_id = captain_pick['element']
                    if captain_id not in captaincy_count:
                        captaincy_count[captain_id] = 0
                    captaincy_count[captain_id] += 1
            
            time.sleep(0.05)  # Rate limiting
        
        # Use successful teams count for percentage calculation
        if successful_teams == 0:
            print("Warning: No team data found for captaincy analysis")
            return []
        
        # Create captaincy stats list
        captaincy_stats = []
        total_captains = sum(captaincy_count.values())
        
        print(f"Found {total_captains} captaincy assignments from {successful_teams} teams")
        
        for player_id, count in captaincy_count.items():
            if player_id in players and count > 0:
                percentage = (count / successful_teams) * 100
                captaincy_stats.append({
                    'player_name': players[player_id]['web_name'],
                    'team_name': self.get_team_name(players[player_id]['team']),
                    'count': count,
                    'percentage': percentage,
                    'points': players[player_id].get('event_points', 0)
                })
        
        # Sort by count (most captained first)
        captaincy_stats.sort(key=lambda x: x['count'], reverse=True)
        
        return captaincy_stats

    def get_player_name(self, player_id: int, players: Dict) -> str:
        """Get player name from ID"""
        if player_id in players:
            return players[player_id]['web_name']
        return "Unknown"
    
    def get_team_name(self, team_id: int) -> str:
        """Get team short name"""
        if hasattr(self, 'teams') and team_id in self.teams:
            return self.teams[team_id]
        return f"Team {team_id}"


def main():
    """Main function to run the FPL email generator"""
    print("=== FPL Mini League Email Generator ===\n")
    
    # Get mini league ID from user
    mini_league_id = input("Enter your Mini League ID: ").strip()
    
    if not mini_league_id.isdigit():
        print("Error: Please enter a valid numeric Mini League ID")
        return
    
    try:
        # Create generator instance
        generator = FPLEmailGenerator(mini_league_id)
        
        # Always cache current gameweek data
        generator.cache_current_gameweek_manually()
        
        # Generate complete report
        filename = generator.generate_complete_report()
        
        print(f"\n✅ Success! Your FPL report has been saved as: {filename}")
        print(f"📧 You can now use this HTML file as an email template")
        print(f"🌐 Or open it in your web browser to view the report")
        print(f"💾 Gameweek data has been cached for future runs")
        
        # Ask if user wants to open the file
        open_file = input("\nWould you like to open the HTML file now? (y/n): ").strip().lower()
        if open_file == 'y':
            os.startfile(filename)  # Windows
            
    except Exception as e:
        print(f"❌ Error: {e}")
        print("Please check your Mini League ID and try again.")


if __name__ == "__main__":
    main()