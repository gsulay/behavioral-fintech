from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
from config import CATEGORIES, get_category
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
# Try to get SECRET_KEY from env, fallback to hardcoded for local dev
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-here-for-mvp')
basedir = os.path.abspath(os.path.dirname(__name__))

# Load DATABASE_URL from .env, fallback to sqlite:///app.db
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///' + os.path.join(basedir, 'app.db'))
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Models
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255))
    first_name = db.Column(db.String(50), nullable=True)
    last_name = db.Column(db.String(50), nullable=True)
    estimated_monthly_wage = db.Column(db.Float, default=0.0)
    
    virtual_tax_rate = db.Column(db.Float, default=0.0)
    initial_liquid_assets = db.Column(db.Float, default=0.0)
    initial_invested_assets = db.Column(db.Float, default=0.0)
    
    currency_symbol = db.Column(db.String(10), default='₱')
    use_arima_wage = db.Column(db.Boolean, default=False)
    
    target_needs = db.Column(db.Integer, default=50)
    target_wants = db.Column(db.Integer, default=30)
    target_goals = db.Column(db.Integer, default=20)
    
    focus_goal_name = db.Column(db.String(120), default='')
    focus_goal_target = db.Column(db.Float, default=0.0)

class Transaction(db.Model):
    __tablename__ = 'transactions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    category_id = db.Column(db.String(50), nullable=False)
    tag = db.Column(db.String(50), nullable=True)
    is_virtual_tax = db.Column(db.Boolean, default=False)
    parent_transaction_id = db.Column(db.Integer, nullable=True)

class VirtualTaxGoal(db.Model):
    __tablename__ = 'virtual_tax_goals'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False) # e.g. "Dubai Vacation"
    category_id = db.Column(db.String(50), nullable=False) # Mapped to specific category or 'all_wants'
    tax_rate = db.Column(db.Float, nullable=False) # e.g. 0.05 for 5%
    goal_amount = db.Column(db.Float, nullable=False, default=1000.0)
    is_active = db.Column(db.Boolean, default=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Authentication & Onboarding Routes ---

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        first_name = request.form.get('first_name', '')
        last_name = request.form.get('last_name', '')
        wage = request.form.get('estimated_monthly_wage', 0, type=float)
        liquid = request.form.get('liquid_assets', 0, type=float)
        invested = request.form.get('invested_assets', 0, type=float)
        tax_rate = request.form.get('tax_rate', 0, type=float) / 100.0 # user enters percentage
        currency_symbol = request.form.get('currency_symbol', '₱')
        
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email address already exists')
            return redirect(url_for('register'))
            
        new_user = User(
            email=email, 
            password_hash=generate_password_hash(password),
            first_name=first_name,
            last_name=last_name,
            estimated_monthly_wage=wage,
            initial_liquid_assets=liquid,
            initial_invested_assets=invested,
            virtual_tax_rate=tax_rate,
            currency_symbol=currency_symbol,
            use_arima_wage=False
        )
        db.session.add(new_user)
        db.session.commit()
        
        goal_name = request.form.get('goal_name', 'General Savings')
        goal_amount = request.form.get('goal_amount', 1000.0, type=float)
        
        if tax_rate > 0:
            initial_goal = VirtualTaxGoal(
                user_id=new_user.id,
                name=goal_name,
                category_id='all_wants',
                tax_rate=tax_rate,
                goal_amount=goal_amount,
                is_active=True
            )
            db.session.add(initial_goal)
            db.session.commit()
        
        login_user(new_user)
        return redirect(url_for('index'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('index'))
        else:
            flash('Please check your login details and try again.')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    return render_template('index.html', categories=CATEGORIES)

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html', categories=CATEGORIES)

def predict_next_month_income(user_id):
    # Fetch all income transactions for the user
    incomes = Transaction.query.filter_by(user_id=user_id).all()
    incomes = [t for t in incomes if get_category(t.category_id) and get_category(t.category_id)['bucket'] == 'Income']
    
    if not incomes:
        return 0.0
        
    df = pd.DataFrame([{
        'date': t.date,
        'amount': t.amount
    } for t in incomes])
    
    df['month'] = df['date'].dt.to_period('M')
    monthly_totals = df.groupby('month')['amount'].sum().reset_index()
    monthly_totals = monthly_totals.sort_values('month')
    
    values = monthly_totals['amount'].values
    
    if len(values) < 3:
        return float(sum(values) / len(values))
        
    try:
        model = ARIMA(values, order=(1, 1, 0))
        model_fit = model.fit()
        forecast = model_fit.forecast(steps=1)
        return max(0.0, float(list(forecast)[0]))
    except Exception as e:
        print(f"ARIMA error: {e}")
        return float(sum(values) / len(values))

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile_view():
    if request.method == 'POST':
        current_user.first_name = request.form.get('first_name', '')
        current_user.last_name = request.form.get('last_name', '')
        current_user.estimated_monthly_wage = request.form.get('estimated_monthly_wage', 0, type=float)
        current_user.use_arima_wage = request.form.get('use_arima_wage') == 'on'
        
        target_needs = int(request.form.get('target_needs', 50))
        target_wants = int(request.form.get('target_wants', 30))
        target_goals = int(request.form.get('target_goals', 20))

        if target_needs + target_wants + target_goals == 100:
            current_user.target_needs = target_needs
            current_user.target_wants = target_wants
            current_user.target_goals = target_goals
        
        db.session.commit()
        flash('Profile updated successfully!')
        return redirect(url_for('profile_view'))
        
    return render_template('profile.html')

@app.route('/virtual-tax')
@login_required
def virtual_tax():
    return render_template('virtual_tax.html')

@app.route('/api/user/tax-rate', methods=['PUT'])
@login_required
def update_global_tax():
    data = request.json
    rate = data.get('rate')
    if rate is None:
         return jsonify({"success": False}), 400
    current_user.virtual_tax_rate = float(rate) / 100.0
    db.session.commit()
    return jsonify({"success": True})

@app.route('/api/virtual-tax-goals', methods=['GET', 'POST', 'DELETE'])
@login_required
def handle_tax_goals():
    if request.method == 'GET':
        goals = VirtualTaxGoal.query.filter_by(user_id=current_user.id).all()
        return jsonify({
            "goals": [
                {
                    "id": g.id, 
                    "name": g.name, 
                    "category": get_category(g.category_id)['label'] if get_category(g.category_id) else g.category_id,
                    "rate": g.tax_rate * 100,
                    "goal_amount": g.goal_amount
                } for g in goals
            ]
        })
    elif request.method == 'POST':
        data = request.json
        new_goal = VirtualTaxGoal(
            user_id=current_user.id,
            name=data['name'],
            category_id=data['category_id'],
            tax_rate=float(data['rate']) / 100.0,
            goal_amount=float(data.get('goal_amount', 1000.0))
        )
        db.session.add(new_goal)
        db.session.commit()
        return jsonify({"success": True})
    elif request.method == 'DELETE':
        goal_id = request.json.get('id')
        goal = VirtualTaxGoal.query.filter_by(id=goal_id, user_id=current_user.id).first()
        if goal:
            db.session.delete(goal)
            db.session.commit()
        return jsonify({"success": True})

@app.route('/api/v1/user-tags/<category_id>', methods=['GET'])
@login_required
def get_user_tags(category_id):
    # Query distinct tags used by this user for this specific category
    tags = db.session.query(Transaction.tag).filter(
        Transaction.user_id == current_user.id,
        Transaction.category_id == category_id,
        Transaction.tag.isnot(None),
        Transaction.tag != ''
    ).distinct().all()
    
    # tags is a list of tuples: [('Coffee',), ('Lunch',)]
    tag_list = [t[0] for t in tags]
    return jsonify({"tags": tag_list})

@app.route('/api/transactions', methods=['POST'])
@login_required
def create_transaction():
    data = request.json
    category_id = data.get('category_id')
    amount = data.get('amount')
    tag = data.get('tag')
    
    if not category_id or not amount:
        return jsonify({"success": False, "error": "Missing data"}), 400
        
    category_info = get_category(category_id)
    if not category_info:
        return jsonify({"success": False, "error": "Invalid category"}), 400
        
    # Log primary
    primary_tx = Transaction(
        user_id=current_user.id,
        amount=amount,
        category_id=category_id,
        tag=tag,
        is_virtual_tax=False
    )
    db.session.add(primary_tx)
    db.session.commit() # commit to get ID
    
    # Virtual Tax Filter for Goals
    if category_info['bucket'] == 'Wants':
        # Get ALL active virtual tax goals for this user
        active_goals = VirtualTaxGoal.query.filter_by(user_id=current_user.id, is_active=True).all()
        
        for goal in active_goals:
            # If the goal maps specifically to the category or is universally applied to 'all_wants'
            # Note: 'personal' & health is excluded from 'all_wants' default sweep
            if goal.category_id == category_id or (goal.category_id == 'all_wants' and category_id != 'personal'):
                tax_amount = amount * goal.tax_rate
                if tax_amount > 0:
                    tax_tx = Transaction(
                        user_id=current_user.id,
                        amount=tax_amount,
                        category_id='virtual_tax_transfer', # Special system category
                        is_virtual_tax=True,
                        parent_transaction_id=primary_tx.id,
                        tag=f"Goal: {goal.name}"
                    )
                    db.session.add(tax_tx)
        
        db.session.commit()
        
    return jsonify({"success": True})

@app.route('/api/v1/dashboard-metrics', methods=['GET'])
@login_required
def dashboard_metrics():
    # Base computations
    now = datetime.utcnow()
    current_month = now.month
    current_year = now.year
    
    timeframe = request.args.get('timeframe', 'month')
    
    # Simple days remaining logic for month view
    import calendar
    import datetime as dt
    
    # Get all transactions for current user
    all_user_tx = Transaction.query.filter_by(user_id=current_user.id).all()
    
    # Filter based on timeframe
    filtered_tx = []
    if timeframe == 'all':
        filtered_tx = all_user_tx
    elif timeframe == 'week':
        # Start of current week (Monday)
        start_of_week = now - dt.timedelta(days=now.weekday())
        start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)
        filtered_tx = [t for t in all_user_tx if t.date >= start_of_week]
    else: # default to 'month'
        filtered_tx = [t for t in all_user_tx if t.date.month == current_month and t.date.year == current_year]
    
    # --- Velocity Calculation ---
    use_arima = getattr(current_user, 'use_arima_wage', False)
    
    if use_arima:
        base_wage = predict_next_month_income(current_user.id)
    else:
        base_wage = getattr(current_user, 'estimated_monthly_wage', 0.0)
        
    if base_wage <= 0:
        base_wage = 5000.0 # Extreme fallback
        
    target_wants_budget = base_wage * (current_user.target_wants / 100.0)
    
    import calendar
    days_in_month = calendar.monthrange(current_year, current_month)[1]
    daily_allowance = target_wants_budget / days_in_month
    
    today_wants_spend = sum(
        t.amount for t in all_user_tx 
        if t.date.year == now.year and t.date.month == now.month and t.date.day == now.day
        and not t.is_virtual_tax 
        and get_category(t.category_id) 
        and get_category(t.category_id)['bucket'] == 'Wants'
        and t.category_id != 'personal' # Personal/Health does not penalize Daily Velocity
    )
    
    velocity = daily_allowance - today_wants_spend
    
    leak_view = request.args.get('leak_view', 'tag') # 'tag' or 'category'
    
    # --- Top 3 Leaks --- (Respects Timeframe)
    leak_counts = {}
    for t in filtered_tx:
        if not t.is_virtual_tax: # Exclude virtual tax from leaks
            if leak_view == 'tag' and t.tag:
                leak_counts[t.tag] = leak_counts.get(t.tag, 0) + 1
            elif leak_view == 'category':
                cat_info = get_category(t.category_id)
                if cat_info and cat_info['bucket'] == 'Wants':
                    label = cat_info['label']
                    leak_counts[label] = leak_counts.get(label, 0) + 1
                    
    top_leaks = sorted([{"tag": k, "count": v} for k, v in leak_counts.items()], key=lambda x: x['count'], reverse=True)[:3]
    
    # --- 50/30/20 Stacked Bars --- (Respects Timeframe)
    spend_needs = sum(t.amount for t in filtered_tx if not t.is_virtual_tax and get_category(t.category_id) and get_category(t.category_id)['bucket'] == 'Needs')
    spend_wants = sum(t.amount for t in filtered_tx if not t.is_virtual_tax and get_category(t.category_id) and get_category(t.category_id)['bucket'] == 'Wants')
    spend_goals = sum(t.amount for t in filtered_tx if not t.is_virtual_tax and get_category(t.category_id) and get_category(t.category_id)['bucket'] == 'Goals/Investments')
    
    # Timeframe adjustment for limits (simplistic scaling)
    limit_needs = base_wage * (current_user.target_needs / 100.0)
    limit_wants = target_wants_budget
    limit_goals = base_wage * (current_user.target_goals / 100.0)
    
    if timeframe == 'week':
        limit_needs /= 4.33
        limit_wants /= 4.33
        limit_goals /= 4.33
    elif timeframe == 'all':
        # Find oldest transaction to estimate months active
        if all_user_tx:
            oldest = min(t.date for t in all_user_tx)
            months_active = max(1, (now.year - oldest.year) * 12 + now.month - oldest.month + 1)
        else:
            months_active = 1
        limit_needs *= months_active
        limit_wants *= months_active
        limit_goals *= months_active
    
    # --- Liquidity Doughnut --- (Global)
    real_incomes = sum(t.amount for t in all_user_tx if get_category(t.category_id) and get_category(t.category_id)['bucket'] == 'Income')
    
    total_expenses = sum(t.amount for t in all_user_tx if not t.is_virtual_tax and get_category(t.category_id) and get_category(t.category_id)['bucket'] != 'Income')
    virtual_tax_transfers = sum(t.amount for t in all_user_tx if t.is_virtual_tax)
    global_spend_goals = sum(t.amount for t in all_user_tx if not t.is_virtual_tax and get_category(t.category_id) and get_category(t.category_id)['bucket'] == 'Goals/Investments')
    
    operating_cash = current_user.initial_liquid_assets + real_incomes - total_expenses - virtual_tax_transfers
    emergency_goals = virtual_tax_transfers + global_spend_goals 
    investments = current_user.initial_invested_assets 
    
    net_worth = operating_cash + emergency_goals + investments
    
    # --- Human Capital Radar --- (Respects Timeframe)
    hc_categories = ['Fitness', 'Medical', 'Education', 'Self-care', 'Other']
    hc_data = {c: 0 for c in hc_categories}
    
    for t in filtered_tx:
        cat_info = get_category(t.category_id)
        if cat_info and cat_info.get('is_human_capital'):
            tag_match = t.tag if t.tag in hc_categories else 'Other'
            hc_data[tag_match] += t.amount
            
    radar_labels = list(hc_data.keys())
    radar_values = list(hc_data.values())

    return jsonify({
        "velocity": max(0, velocity), # Don't show negative velocity, just 0
        "leaks": top_leaks,
        "bar": {
            "actual": [spend_needs, spend_wants, spend_goals],
            "limit": [limit_needs, limit_wants, limit_goals]
        },
        "doughnut": {
            "operating": max(0, operating_cash),
            "emergency": emergency_goals,
            "investments": investments,
            "net_worth": net_worth
        },
        "radar": {
            "labels": radar_labels,
            "values": radar_values
        }
    })

@app.route('/api/v1/transactions', methods=['GET'])
@login_required
def list_transactions():
    timeframe = request.args.get('timeframe', 'month')
    now = datetime.utcnow()
    import datetime as dt
    
    query = Transaction.query.filter_by(user_id=current_user.id)
    
    if timeframe == 'week':
        start_of_week = now - dt.timedelta(days=now.weekday())
        start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)
        query = query.filter(Transaction.date >= start_of_week)
    elif timeframe == 'month':
        start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        query = query.filter(Transaction.date >= start_of_month)
        
    transactions = query.order_by(Transaction.date.desc()).limit(100).all()
    
    results = []
    for t in transactions:
        cat_info = get_category(t.category_id)
        label = cat_info['label'] if cat_info else "System Transfer"
        bucket = cat_info['bucket'] if cat_info else ("Virtual Tax" if t.is_virtual_tax else "Unknown")
        results.append({
            "id": t.id,
            "date": t.date.strftime("%b %d, %Y %H:%M"),
            "category_label": label,
            "bucket": bucket,
            "amount": t.amount,
            "tag": t.tag if t.tag else "-",
            "is_virtual_tax": t.is_virtual_tax
        })
        
    return jsonify({"transactions": results})

@app.route('/api/v1/transactions/<int:transaction_id>', methods=['DELETE'])
@login_required
def delete_transaction(transaction_id):
    tx = Transaction.query.filter_by(id=transaction_id, user_id=current_user.id).first()
    if not tx:
        return jsonify({"success": False, "error": "Transaction not found"}), 404
        
    # Also delete any associated virtual tax transfer
    virtual_tax_tx = Transaction.query.filter_by(parent_transaction_id=tx.id).all()
    for vtx in virtual_tax_tx:
        db.session.delete(vtx)
        
    db.session.delete(tx)
    db.session.commit()
    
    return jsonify({"success": True})

@app.route('/api/v1/tax-metrics', methods=['GET'])
@login_required
def tax_metrics():
    # Gather transactions that are virtual taxes
    tax_tx = Transaction.query.filter_by(user_id=current_user.id, is_virtual_tax=True).all()
    
    total_tax_collected = sum(t.amount for t in tax_tx)
    
    # Group by tag (which stores the Goal name)
    source_breakdown = {}
    for t in tax_tx:
        tag = t.tag or "Legacy Global Tax"
        source_breakdown[tag] = source_breakdown.get(tag, 0) + t.amount
        
    # Get active goals to pair with collected amounts for progress bars
    goals = VirtualTaxGoal.query.filter_by(user_id=current_user.id, is_active=True).all()
    goal_progress = []
    for g in goals:
        tag_key = f"Goal: {g.name}"
        collected = source_breakdown.get(tag_key, 0.0)
        goal_progress.append({
            "name": g.name,
            "goal_amount": g.goal_amount,
            "collected": collected,
            "percentage": min(100, (collected / g.goal_amount * 100)) if g.goal_amount > 0 else 0
        })
        
    doughnut_labels = list(source_breakdown.keys())
    doughnut_values = list(source_breakdown.values())
    
    return jsonify({
        "total_collected": total_tax_collected,
        "goal_progress": goal_progress,
        "doughnut": {
            "labels": doughnut_labels,
            "values": doughnut_values
        }
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)
