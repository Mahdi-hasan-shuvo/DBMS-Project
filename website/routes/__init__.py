def register_blueprints(app):
<<<<<<< HEAD
    from . import (alerts, auth, categories, customers, dashboard, medicines, purchases, reports,
                   sales, suppliers, system)

    for module in (auth, dashboard, medicines, categories, suppliers, customers, purchases, sales,
=======
    from . import (alerts, categories, customers, dashboard, medicines, purchases, reports,
                   sales, suppliers, system)

    for module in (dashboard, medicines, categories, suppliers, customers, purchases, sales,
>>>>>>> 9abb8d73eccca1e0af8ca31fb4ab99e64649c30a
                   alerts, reports, system):
        app.register_blueprint(module.bp)
