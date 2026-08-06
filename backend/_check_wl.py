from app.schemas import CalculationIn, CalculationLayerIn
from app.services.calculation_service import run_calculation
from app.database import SessionLocal
from sqlalchemy import text

db = SessionLocal()
mats = db.execute(text("SELECT id, name FROM materials WHERE name LIKE '%EVA%' OR name LIKE '%醋酸乙烯%'")).fetchall()
print('EVA candidates:', mats)
if mats:
    mid = mats[0][0]
    lay = CalculationLayerIn(material_id=mid, thickness=100.0, unit='um')
    d = CalculationIn(
        layers=[lay],
        wavelength_min_nm=300,
        wavelength_max_nm=800,
        sample_points=200,
        grid_type='linear',
        angle_incidence_deg=0,
    )
    out = run_calculation(db, d)
    wl = out.optical.wavelengths_nm
    print('wavelengths_nm: min=', wl[0], 'max=', wl[-1], 'len=', len(wl))
    if out.par:
        print('par_mean_t:', out.par.t_par)
    if out.longwave:
        print('emissivity:', out.longwave.emissivity)
db.close()
