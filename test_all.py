import pytest
from app import app, db, User, Transaction, VirtualTaxGoal
import json
from datetime import datetime
import datetime as dt
import calendar
from werkzeug.security import generate_password_hash

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['WTF_CSRF_ENABLED'] = False
    
    with app.test_client() as client:
        with app.app_context():
            db.drop_all()
            db.create_all()
            
            # Create a test user for tests that expect one
            user = User(
                email='test@example.com',
                password_hash='pbkdf2:sha256:260000$test$test',
                virtual_tax_rate=0.15,
                initial_liquid_assets=1000.0,
                target_wants=30,
                target_needs=50,
                target_goals=20
            )
            db.session.add(user)
            db.session.commit()
            
            yield client
            
            db.session.remove()
            db.drop_all()

def login(client, email, password):
    return client.post('/login', data=dict(
        email=email,
        password=password
    ), follow_redirects=True)

# --- App Tests ---

def test_api_transactions_creation(client):
    with client.application.test_request_context():
        with client.session_transaction() as sess:
            sess['_user_id'] = '1'
            sess['_fresh'] = True
            
    response = client.post('/api/transactions', 
                           json={"category_id": "dining", "amount": 50.0, "tag": "Dinner"},
                           headers={'Content-Type': 'application/json'},
                           environ_base={'HTTP_COOKIE': 'session=test'}
                           )

def test_virtual_tax_logic(client):
    with app.app_context():
        user = User.query.first()
        
        amount = 100.0
        primary_tx = Transaction(
            user_id=user.id,
            amount=amount,
            category_id='dining',
            tag='Custom',
            is_virtual_tax=False
        )
        db.session.add(primary_tx)
        db.session.commit()
        
        tax_amount = amount * user.virtual_tax_rate
        tax_tx = Transaction(
            user_id=user.id,
            amount=tax_amount,
            category_id='virtual_tax_transfer', 
            is_virtual_tax=True,
            parent_transaction_id=primary_tx.id
        )
        db.session.add(tax_tx)
        db.session.commit()
        
        txs = Transaction.query.all()
        assert len(txs) == 2
        assert txs[0].amount == 100.0
        assert txs[1].amount == 15.0
        assert txs[1].is_virtual_tax == True

def test_timeframe_filtering_app(client):
    with app.app_context():
        user = User.query.first()
        now = datetime.utcnow()
        
        tx1 = Transaction(user_id=user.id, amount=10, category_id='dining', date=now)
        tx2 = Transaction(user_id=user.id, amount=20, category_id='dining', date=now - dt.timedelta(days=10))
        tx3 = Transaction(user_id=user.id, amount=30, category_id='dining', date=now - dt.timedelta(days=40))
        
        db.session.add_all([tx1, tx2, tx3])
        db.session.commit()
        
        all_tx = Transaction.query.all()
        assert len(all_tx) == 3
        
        month_tx = [t for t in all_tx if t.date.month == now.month and t.date.year == now.year]
        assert len(month_tx) == 2
        assert sum(t.amount for t in month_tx) == 30

        start_of_week = now - dt.timedelta(days=now.weekday())
        start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)
        week_tx = [t for t in all_tx if t.date >= start_of_week]
        
        assert len(week_tx) >= 1

# --- Core/Profile Tests ---

def test_profile_update_core(client):
    user = User(
        email='profiletest@test.com',
        password_hash=generate_password_hash('hash'),
        first_name='Old',
        last_name='Name',
        initial_liquid_assets=1000,
        initial_invested_assets=0,
        virtual_tax_rate=0.0
    )
    db.session.add(user)
    db.session.commit()

    client.post('/login', data={'email': 'profiletest@test.com', 'password': 'hash'})

    response = client.post('/profile', data={
        'first_name': 'New',
        'last_name': 'Name',
        'estimated_monthly_wage': '8000',
        'use_arima_wage': 'on'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    
    updated_user = User.query.filter_by(email='profiletest@test.com').first()
    assert updated_user.first_name == 'New'
    assert updated_user.estimated_monthly_wage == 8000.0
    assert updated_user.use_arima_wage is True

def test_registration_goal_creation(client):
    response = client.post('/register', data={
        'email': 'newguy@test.com',
        'password': 'hash',
        'first_name': 'New',
        'last_name': 'Guy',
        'estimated_monthly_wage': '5000',
        'liquid_assets': '100',
        'invested_assets': '0',
        'tax_rate': '15',
        'goal_name': 'My First House',
        'goal_amount': '50000'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    
    new_user = User.query.filter_by(email='newguy@test.com').first()
    assert new_user is not None
    
    goals = VirtualTaxGoal.query.filter_by(user_id=new_user.id).all()
    assert len(goals) == 1
    assert goals[0].name == 'My First House'
    assert goals[0].goal_amount == 50000.0
    assert goals[0].tax_rate == 0.15
    assert goals[0].category_id == 'all_wants'

def test_multi_goal_virtual_taxes_and_personal_exception(client):
    user = User(
        email='goaltest@test.com',
        password_hash=generate_password_hash('hash'),
        first_name='Goal',
        last_name='Tester',
        initial_liquid_assets=1000,
        initial_invested_assets=0,
        virtual_tax_rate=0.0
    )
    db.session.add(user)
    db.session.commit()

    goal1 = VirtualTaxGoal(
        user_id=user.id,
        name='Vacation',
        category_id='all_wants',
        tax_rate=0.10,
        goal_amount=1000.0
    )
    goal2 = VirtualTaxGoal(
        user_id=user.id,
        name='Car',
        category_id='dining',
        tax_rate=0.05,
        goal_amount=5000.0
    )
    db.session.add(goal1)
    db.session.add(goal2)
    db.session.commit()

    client.post('/login', data={'email': 'goaltest@test.com', 'password': 'hash'})

    client.post('/api/transactions', json={'category_id': 'dining','amount': 100.0,'tag': 'McDonalds'})
    
    txs = Transaction.query.filter_by(user_id=user.id).all()
    assert len(txs) == 3

    client.post('/api/transactions', json={'category_id': 'personal','amount': 100.0,'tag': 'Gym'})
    txs_after = Transaction.query.filter_by(user_id=user.id).all()
    assert len(txs_after) == 4

def test_temporal_filtering_core(client):
    user = User(
        email='temporaltest@test.com',
        password_hash='testhash',
        first_name='Temporal',
        last_name='Tester',
        initial_liquid_assets=1000,
        initial_invested_assets=0,
        estimated_monthly_wage=5000.0,
        virtual_tax_rate=0.0
    )
    db.session.add(user)
    db.session.commit()
    
    with client.session_transaction() as sess:
        sess['_user_id'] = str(user.id)
    
    now = dt.datetime.utcnow()
    tx_today = Transaction(user_id=user.id, amount=100.0, category_id='groceries', tag='today_tx', date=now)
    db.session.add(tx_today)
    
    try:
        last_month = now.replace(month=now.month - 1)
    except ValueError:
        if now.month == 1:
            last_month = now.replace(month=12, year=now.year - 1)
        else:
            last_month = now - dt.timedelta(days=30)
            
    tx_last_month = Transaction(user_id=user.id, amount=500.0, category_id='housing', tag='last_month_tx', date=last_month)
    db.session.add(tx_last_month)
    db.session.commit()
    
    response = client.get('/api/v1/dashboard-metrics?timeframe=month')
    data = response.get_json()
    assert data['bar']['actual'][0] == 100.0
    
    response_all = client.get('/api/v1/dashboard-metrics?timeframe=all')
    data_all = response_all.get_json()
    assert data_all['bar']['actual'][0] == 600.0

def test_daily_velocity_isolation_and_deletion(client):
    user = User(
        email='velocitytest@test.com',
        password_hash=generate_password_hash('123'),
        first_name='Velocity',
        last_name='Tester',
        initial_liquid_assets=1000,
        initial_invested_assets=0,
        estimated_monthly_wage=6000.0,
        virtual_tax_rate=0.0
    )
    db.session.add(user)
    db.session.commit()
    
    client.post('/login', data={'email': 'velocitytest@test.com', 'password': '123'})
    now = dt.datetime.utcnow()
    
    days_left = calendar.monthrange(now.year, now.month)[1]
    daily_allowance = 1800.0 / days_left
    
    yesterday_tx = Transaction(user_id=user.id, amount=50.0, date=now - dt.timedelta(days=1), category_id='dining')
    db.session.add(yesterday_tx)
    
    today_tx = Transaction(user_id=user.id, amount=10.0, date=now, category_id='entertainment')
    db.session.add(today_tx)
    db.session.commit()
    
    expected_velocity = daily_allowance - 10.0
    
    response = client.get('/api/v1/dashboard-metrics?timeframe=month')
    data = response.get_json()
    assert abs(data['velocity'] - expected_velocity) < 0.01

    response = client.delete(f'/api/v1/transactions/{yesterday_tx.id}')
    assert response.status_code == 200
    assert Transaction.query.get(yesterday_tx.id) is None
    
    re_response = client.get('/api/v1/dashboard-metrics?timeframe=month')
    re_data = re_response.get_json()
    assert abs(re_data['velocity'] - expected_velocity) < 0.01

# --- Phase5 Specific Tests ---

def test_profile_update_phase5(client):
    user = User(
        email='profiletest2@test.com',
        password_hash=generate_password_hash('hash'),
        first_name='Old',
        last_name='Name',
        initial_liquid_assets=1000,
        initial_invested_assets=0,
        virtual_tax_rate=0.0
    )
    db.session.add(user)
    db.session.commit()

    client.post('/login', data={'email': 'profiletest2@test.com', 'password': 'hash'})

    response = client.post('/profile', data={
        'first_name': 'New',
        'last_name': 'Name',
        'estimated_monthly_wage': '8000'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    
    updated_user = User.query.filter_by(email='profiletest2@test.com').first()
    assert updated_user.first_name == 'New'
    assert updated_user.estimated_monthly_wage == 8000.0

def test_multi_goal_virtual_taxes(client):
    user = User(
        email='goaltest2@test.com',
        password_hash=generate_password_hash('hash'),
        first_name='Goal',
        last_name='Tester',
        initial_liquid_assets=1000,
        initial_invested_assets=0,
        virtual_tax_rate=0.0
    )
    db.session.add(user)
    db.session.commit()

    goal1 = VirtualTaxGoal(
        user_id=user.id,
        name='Vacation',
        category_id='all_wants',
        tax_rate=0.10,
        goal_amount=1000.0
    )
    goal2 = VirtualTaxGoal(
        user_id=user.id,
        name='Car',
        category_id='dining',
        tax_rate=0.05,
        goal_amount=5000.0
    )
    db.session.add(goal1)
    db.session.add(goal2)
    db.session.commit()

    client.post('/login', data={'email': 'goaltest2@test.com', 'password': 'hash'})

    response = client.post('/api/transactions', json={
        'category_id': 'dining',
        'amount': 100.0,
        'tag': 'McDonalds'
    })
    
    assert response.status_code == 200

    txs = Transaction.query.filter_by(user_id=user.id).all()
    assert len(txs) == 3

    primary = [t for t in txs if not t.is_virtual_tax][0]
    taxes = [t for t in txs if t.is_virtual_tax]
    
    assert primary.amount == 100.0
    assert len(taxes) == 2
    
    tax_amounts = [t.amount for t in taxes]
    assert 10.0 in tax_amounts # Vacation goal
    assert 5.0 in tax_amounts  # Car goal

    response = client.post('/api/transactions', json={
        'category_id': 'entertainment',
        'amount': 200.0,
        'tag': 'Movie'
    })
    
    txs = Transaction.query.filter_by(user_id=user.id).all()
    assert len(txs) == 5
    movie_taxes = [t for t in txs if t.is_virtual_tax and t.parent_transaction_id > primary.id]
    assert len(movie_taxes) == 1
    assert movie_taxes[0].amount == 20.0

# --- Temporal Detailed Tests ---

def test_temporal_filtering_detailed(client):
    user = User(
        email='temporaltest2@test.com',
        password_hash='testhash',
        first_name='Temporal',
        last_name='Tester',
        initial_liquid_assets=1000,
        initial_invested_assets=0,
        virtual_tax_rate=0.0
    )
    db.session.add(user)
    db.session.commit()
    
    with client.session_transaction() as sess:
        sess['_user_id'] = str(user.id)
    
    now = datetime.utcnow()
    
    tx_today = Transaction(
        user_id=user.id,
        amount=100.0,
        category_id='groceries',
        tag='today_tx',
        date=now
    )
    db.session.add(tx_today)
    
    try:
        last_month = now.replace(month=now.month - 1)
    except ValueError:
        if now.month == 1:
            last_month = now.replace(month=12, year=now.year - 1)
        else:
            last_month = now - dt.timedelta(days=30)
            
    tx_last_month = Transaction(
        user_id=user.id,
        amount=500.0,
        category_id='housing',
        tag='last_month_tx',
        date=last_month
    )
    db.session.add(tx_last_month)
    db.session.commit()
    
    response = client.get('/api/v1/dashboard-metrics?timeframe=month')
    assert response.status_code == 200
    data = response.get_json()
    
    assert data['bar']['actual'][0] == 100.0, "Monthly scope failed to filter out a transaction from exactly last month!"
    
    response_all = client.get('/api/v1/dashboard-metrics?timeframe=all')
    assert response_all.status_code == 200
    data_all = response_all.get_json()
    
    assert data_all['bar']['actual'][0] == 600.0, "All-time scope failed to include historical transactions!"

# --- Velocity Detailed Tests ---

def test_transaction_deletion(client):
    user = User(
        email='deltest@test.com', 
        password_hash=generate_password_hash('123'), 
        first_name='Del', 
        last_name='Tester', 
        initial_liquid_assets=1000, 
        initial_invested_assets=0, 
        virtual_tax_rate=0.0
    )
    db.session.add(user)
    db.session.commit()
    client.post('/login', data={'email': 'deltest@test.com', 'password': '123'})
    
    tx = Transaction(user_id=user.id, amount=50.0, date=dt.datetime.utcnow(), category_id='dining')
    db.session.add(tx)
    db.session.commit()
    
    tx_id = tx.id
    
    response = client.delete(f'/api/v1/transactions/{tx_id}')
    assert response.status_code == 200
    
    data = response.get_json()
    assert data['success'] == True
    
    deleted_tx = Transaction.query.get(tx_id)
    assert deleted_tx is None
