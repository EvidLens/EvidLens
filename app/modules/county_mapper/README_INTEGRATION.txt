EVIDLENS COUNTY MAPPER — INTEGRATION NOTES

1. Copy the county_mapper directory into app/modules/.
2. This module expects:
   - app.database.Base (SQLAlchemy declarative Base)
   - app.database.get_db (generator yielding SQLAlchemy Session)
   - request.state.user populated by your authentication middleware
   - user.role, user.id and optionally user.workspace_id
3. Register in app/main.py:
   from app.modules.county_mapper.router import router as county_mapper_router
   app.include_router(county_mapper_router)
4. Ensure your existing Jinja2/HTML setup allows the module's local templates.
   The module uses its own Jinja2Templates instance.
5. Create database tables using your migration workflow. Import all models from
   app.modules.county_mapper.models in Alembic env.py, then:
   alembic revision --autogenerate -m "add county mapper"
   alembic upgrade head
6. Install dependencies:
   pip install fastapi sqlalchemy jinja2 python-multipart pandas openpyxl
7. Register the county list once:
   POST /api/county-mapper/counties/seed (authenticated editor/admin)
8. Open /county-mapper/

IMPORTANT:
- The code assumes your Base is exported from app.database. If not, change the
  import in models.py to your actual Base import.
- Update dependencies.py to your exact database dependency import.
- The host authentication middleware must set request.state.user. Adapt this
  in dependencies.py if your app uses a different current-user dependency.
- Add your existing CSRF protection to HTML form endpoints if your app uses
  cookie-based authentication.
- Configure workspace filtering consistently with your application's tenancy
  model before multi-tenant production use.
- No county population, boundaries, electoral results, competitor listings,
  or socioeconomic statistics are fabricated. Seed creates county identity
  records only. Upload sourced datasets to populate actual indicators/features.
- OpenStreetMap tiles are loaded from the public tile service. For production
  scale, use a licensed tile provider or self-hosted tiles and comply with its
  usage policy.
- CSV import expects columns: county (or county_name), indicator (or metric),
  value. Optional: unit, source, reference_period, geography_level.
- GeoJSON imports create geographic feature records.
