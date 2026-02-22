# config.py

CATEGORIES = [
    # Income
    {
        "id": "income",
        "label": "Income",
        "bucket": "Income",
        "color": "bg-emerald-600",
        "icon": "fa-sack-dollar",
        "sub_tags": ["Salary", "Bonus", "Side Hustle"],
        "is_human_capital": False
    },
    # Needs (50%)
    {
        "id": "housing",
        "label": "Housing",
        "bucket": "Needs",
        "color": "bg-blue-500",
        "icon": "fa-home",
        "sub_tags": ["Rent", "Mortgage", "Maintenance"],
        "is_human_capital": False
    },
    {
        "id": "groceries",
        "label": "Groceries",
        "bucket": "Needs",
        "color": "bg-green-500",
        "icon": "fa-shopping-basket",
        "sub_tags": ["Supermarket", "Farmers Market", "Bulk"],
        "is_human_capital": False
    },
    {
        "id": "transport",
        "label": "Transport",
        "bucket": "Needs",
        "color": "bg-gray-500",
        "icon": "fa-car",
        "sub_tags": ["Gas", "Transit", "Rideshare"],
        "is_human_capital": False
    },
    {
        "id": "bills_utilities",
        "label": "Bills/Utilities",
        "bucket": "Needs",
        "color": "bg-yellow-500",
        "icon": "fa-bolt",
        "sub_tags": ["Electricity", "Water", "Internet", "Phone"],
        "is_human_capital": False
    },
    # Wants (30%)
    {
        "id": "dining",
        "label": "Dining Out",
        "bucket": "Wants",
        "color": "bg-orange-500",
        "icon": "fa-utensils",
        "sub_tags": ["Restaurants", "Coffee", "Takeout", "Bars"],
        "is_human_capital": False
    },
    {
        "id": "entertainment",
        "label": "Entertainment",
        "bucket": "Wants",
        "color": "bg-purple-500",
        "icon": "fa-film",
        "sub_tags": ["Movies", "Events", "Subscriptions"],
        "is_human_capital": False
    },
    {
        "id": "shopping",
        "label": "Shopping",
        "bucket": "Wants",
        "color": "bg-pink-500",
        "icon": "fa-shopping-bag",
        "sub_tags": ["Clothing", "Electronics", "Hobbies"],
        "is_human_capital": False
    },
    {
        "id": "personal",
        "label": "Personal & Health",
        "bucket": "Wants",
        "color": "bg-teal-500",
        "icon": "fa-heartbeat",
        "sub_tags": ["Fitness", "Medical", "Education", "Self-care"],
        "is_human_capital": True
    },
    # Goals/Investments (20%)
    {
        "id": "savings",
        "label": "Savings",
        "bucket": "Goals/Investments",
        "color": "bg-indigo-500",
        "icon": "fa-piggy-bank",
        "sub_tags": ["Emergency Fund", "Travel Fund", "Large Purchase"],
        "is_human_capital": False
    },
    {
        "id": "investing",
        "label": "Investing",
        "bucket": "Goals/Investments",
        "color": "bg-cyan-500",
        "icon": "fa-chart-line",
        "sub_tags": ["Brokerage", "Retirement", "Crypto"],
        "is_human_capital": False
    }
]

def get_category(category_id):
    return next((c for c in CATEGORIES if c["id"] == category_id), None)
