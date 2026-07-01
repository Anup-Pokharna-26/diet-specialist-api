"""
app/models/__init__.py

WHY IMPORT EVERY MODEL HERE?
------------------------------
`Base.metadata` (in app/db/base_class.py) only knows about a model class
once that class has been IMPORTED somewhere in the running program --
just defining a class in a file nobody imports doesn't register it.

By importing every model here, anyone who does `from app.models import
User` (or even just `import app.models`) triggers ALL of these imports
as a side effect, guaranteeing Base.metadata is fully populated. This is
exactly what Alembic's env.py relies on (see the import there).

The `# noqa: F401` comments tell linters "yes, I know this import looks
unused -- it's intentional, don't warn me about it."
"""

from app.models.diet_plan import DietPlan, Meal  # noqa: F401
from app.models.goal import Goal  # noqa: F401
from app.models.profile import UserProfile  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.workout_plan import WorkoutExercise, WorkoutPlan  # noqa: F401
