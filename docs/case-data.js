window.recordLeverage = {
  "n": 70,
  "record_index": 68,
  "record_value": 47.3,
  "periods": [
    {
      "period": 20.0,
      "models": [
        {
          "id": "gumbel-lmom",
          "label": "Gumbel · L-moments",
          "before": 41.585404474375245,
          "after": 41.06688188180325,
          "delta": 0.5185225925719976,
          "parameters_before": {
            "location": 36.78939077438074,
            "scale": 1.6147132756815001,
            "shape": 0.0,
            "slope": 0.0
          },
          "parameters_after": {
            "location": 36.74215979371763,
            "scale": 1.4560396625374246,
            "shape": 0.0,
            "slope": 0.0
          },
          "endpoint_before": null,
          "endpoint_after": null,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            40.529227640712556,
            42.71465966845395
          ],
          "bootstrap_valid": 399,
          "bootstrap_total": 399
        },
        {
          "id": "gev-lmom",
          "label": "GEV · L-moments",
          "before": 41.01453849598295,
          "after": 40.22123034989674,
          "delta": 0.7933081460862041,
          "parameters_before": {
            "location": 37.01560727179176,
            "scale": 1.9647954925516886,
            "shape": -0.2728479098615919,
            "slope": 0.0
          },
          "parameters_after": {
            "location": 37.10172263988196,
            "scale": 1.9176806209824693,
            "shape": -0.4561407298992135,
            "slope": 0.0
          },
          "endpoint_before": 44.21667211978115,
          "endpoint_after": 41.30586512329096,
          "support_ok": false,
          "withheld_support_ok": true,
          "interval": null,
          "bootstrap_valid": 0,
          "bootstrap_total": 0
        },
        {
          "id": "gev-mle",
          "label": "GEV · Stationary MLE",
          "before": 41.83923110034716,
          "after": 40.19936715242862,
          "delta": 1.639863947918542,
          "parameters_before": {
            "location": 36.842911961622846,
            "scale": 1.988074632714515,
            "shape": -0.11583064701337838,
            "slope": 0.0
          },
          "parameters_after": {
            "location": 37.11638465261782,
            "scale": 1.9187768566556596,
            "shape": -0.46682344176216184,
            "slope": 0.0
          },
          "endpoint_before": 54.00654424699628,
          "endpoint_after": 41.226668509428166,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            40.54892642169328,
            42.840098811867584
          ],
          "bootstrap_valid": 399,
          "bootstrap_total": 399
        },
        {
          "id": "gev-trend",
          "label": "GEV · Location trend",
          "before": 42.541292347408195,
          "after": 40.72802157234991,
          "delta": 1.8132707750582853,
          "parameters_before": {
            "location": 37.75085884548392,
            "scale": 1.9649800615334165,
            "shape": -0.1376647071644545,
            "slope": 0.24455386988182296
          },
          "parameters_after": {
            "location": 37.737748807084174,
            "scale": 1.876648816346105,
            "shape": -0.4740691894298937,
            "slope": 0.1687440577188109
          },
          "endpoint_before": 52.02452492887629,
          "endpoint_after": 41.69634569165059,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            41.16783276714028,
            43.648891410283895
          ],
          "bootstrap_valid": 399,
          "bootstrap_total": 399
        }
      ],
      "calibration": {
        "grid_shapes": [
          -0.45,
          -0.3,
          -0.15,
          0.0,
          0.15,
          0.3,
          0.45
        ],
        "gev_grid_p": [
          0.0001,
          0.0001,
          0.0011,
          0.12,
          0.4626,
          0.7492,
          0.9063
        ],
        "gev_grid_max_p": 0.9063,
        "gumbel_p": 0.0626,
        "naive_p": 0.0012,
        "reference_draws": 9999,
        "resolution": 0.0001,
        "gev_invalid_reference_fits": [
          0,
          0,
          0,
          0,
          0,
          0,
          0
        ],
        "gumbel_invalid_reference_fits": 0,
        "statistic_gev": 0.4037611797734364,
        "statistic_gumbel": 0.32112363252426546,
        "gev_bonferroni_p": 1.0
      }
    },
    {
      "period": 50.0,
      "models": [
        {
          "id": "gumbel-lmom",
          "label": "Gumbel · L-moments",
          "before": 43.08990292624459,
          "after": 42.423537240460256,
          "delta": 0.666365685784335,
          "parameters_before": {
            "location": 36.78939077438074,
            "scale": 1.6147132756815001,
            "shape": 0.0,
            "slope": 0.0
          },
          "parameters_after": {
            "location": 36.74215979371763,
            "scale": 1.4560396625374246,
            "shape": 0.0,
            "slope": 0.0
          },
          "endpoint_before": null,
          "endpoint_after": null,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            41.72729480047403,
            44.51442196168066
          ],
          "bootstrap_valid": 399,
          "bootstrap_total": 399
        },
        {
          "id": "gev-lmom",
          "label": "GEV · L-moments",
          "before": 41.73336024312166,
          "after": 40.596768019247655,
          "delta": 1.136592223874004,
          "parameters_before": {
            "location": 37.01560727179176,
            "scale": 1.9647954925516886,
            "shape": -0.2728479098615919,
            "slope": 0.0
          },
          "parameters_after": {
            "location": 37.10172263988196,
            "scale": 1.9176806209824693,
            "shape": -0.4561407298992135,
            "slope": 0.0
          },
          "endpoint_before": 44.21667211978115,
          "endpoint_after": 41.30586512329096,
          "support_ok": false,
          "withheld_support_ok": true,
          "interval": null,
          "bootstrap_valid": 0,
          "bootstrap_total": 0
        },
        {
          "id": "gev-mle",
          "label": "GEV · Stationary MLE",
          "before": 43.08400293689084,
          "after": 40.56170581785779,
          "delta": 2.5222971190330483,
          "parameters_before": {
            "location": 36.842911961622846,
            "scale": 1.988074632714515,
            "shape": -0.11583064701337838,
            "slope": 0.0
          },
          "parameters_after": {
            "location": 37.11638465261782,
            "scale": 1.9187768566556596,
            "shape": -0.46682344176216184,
            "slope": 0.0
          },
          "endpoint_before": 54.00654424699628,
          "endpoint_after": 41.226668509428166,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            41.10406606254464,
            44.7717105699114
          ],
          "bootstrap_valid": 399,
          "bootstrap_total": 399
        },
        {
          "id": "gev-trend",
          "label": "GEV · Location trend",
          "before": 43.68290808117525,
          "after": 41.073775722285035,
          "delta": 2.609132358890214,
          "parameters_before": {
            "location": 37.75085884548392,
            "scale": 1.9649800615334165,
            "shape": -0.1376647071644545,
            "slope": 0.24455386988182296
          },
          "parameters_after": {
            "location": 37.737748807084174,
            "scale": 1.876648816346105,
            "shape": -0.4740691894298937,
            "slope": 0.1687440577188109
          },
          "endpoint_before": 52.02452492887629,
          "endpoint_after": 41.69634569165059,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            41.865815338991915,
            45.16848447019205
          ],
          "bootstrap_valid": 399,
          "bootstrap_total": 399
        }
      ],
      "calibration": {
        "grid_shapes": [
          -0.45,
          -0.3,
          -0.15,
          0.0,
          0.15,
          0.3,
          0.45
        ],
        "gev_grid_p": [
          0.0001,
          0.0001,
          0.005,
          0.2212,
          0.6147,
          0.859,
          0.9555
        ],
        "gev_grid_max_p": 0.9555,
        "gumbel_p": 0.0626,
        "naive_p": 0.0012,
        "reference_draws": 9999,
        "resolution": 0.0001,
        "gev_invalid_reference_fits": [
          0,
          0,
          0,
          0,
          0,
          0,
          0
        ],
        "gumbel_invalid_reference_fits": 0,
        "statistic_gev": 0.5784786397274895,
        "statistic_gumbel": 0.41268359889039186,
        "gev_bonferroni_p": 1.0
      }
    },
    {
      "period": 100.0,
      "models": [
        {
          "id": "gumbel-lmom",
          "label": "Gumbel · L-moments",
          "before": 44.21731280097287,
          "after": 43.4401595214952,
          "delta": 0.7771532794776732,
          "parameters_before": {
            "location": 36.78939077438074,
            "scale": 1.6147132756815001,
            "shape": 0.0,
            "slope": 0.0
          },
          "parameters_after": {
            "location": 36.74215979371763,
            "scale": 1.4560396625374246,
            "shape": 0.0,
            "slope": 0.0
          },
          "endpoint_before": null,
          "endpoint_after": null,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            42.620156290413455,
            45.86309053560062
          ],
          "bootstrap_valid": 399,
          "bootstrap_total": 399
        },
        {
          "id": "gev-lmom",
          "label": "GEV · L-moments",
          "before": 42.16411209001305,
          "after": 40.79017286040317,
          "delta": 1.3739392296098814,
          "parameters_before": {
            "location": 37.01560727179176,
            "scale": 1.9647954925516886,
            "shape": -0.2728479098615919,
            "slope": 0.0
          },
          "parameters_after": {
            "location": 37.10172263988196,
            "scale": 1.9176806209824693,
            "shape": -0.4561407298992135,
            "slope": 0.0
          },
          "endpoint_before": 44.21667211978115,
          "endpoint_after": 41.30586512329096,
          "support_ok": false,
          "withheld_support_ok": true,
          "interval": null,
          "bootstrap_valid": 0,
          "bootstrap_total": 0
        },
        {
          "id": "gev-mle",
          "label": "GEV · Stationary MLE",
          "before": 43.932578149140056,
          "after": 40.74666669912518,
          "delta": 3.1859114500148777,
          "parameters_before": {
            "location": 36.842911961622846,
            "scale": 1.988074632714515,
            "shape": -0.11583064701337838,
            "slope": 0.0
          },
          "parameters_after": {
            "location": 37.11638465261782,
            "scale": 1.9187768566556596,
            "shape": -0.46682344176216184,
            "slope": 0.0
          },
          "endpoint_before": 54.00654424699628,
          "endpoint_after": 41.226668509428166,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            41.41037768572434,
            46.13177626042465
          ],
          "bootstrap_valid": 399,
          "bootstrap_total": 399
        },
        {
          "id": "gev-trend",
          "label": "GEV · Location trend",
          "before": 44.447367569894894,
          "after": 41.24921277451307,
          "delta": 3.198154795381825,
          "parameters_before": {
            "location": 37.75085884548392,
            "scale": 1.9649800615334165,
            "shape": -0.1376647071644545,
            "slope": 0.24455386988182296
          },
          "parameters_after": {
            "location": 37.737748807084174,
            "scale": 1.876648816346105,
            "shape": -0.4740691894298937,
            "slope": 0.1687440577188109
          },
          "endpoint_before": 52.02452492887629,
          "endpoint_after": 41.69634569165059,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            42.19616986374471,
            46.37751796410113
          ],
          "bootstrap_valid": 399,
          "bootstrap_total": 399
        }
      ],
      "calibration": {
        "grid_shapes": [
          -0.45,
          -0.3,
          -0.15,
          0.0,
          0.15,
          0.3,
          0.45
        ],
        "gev_grid_p": [
          0.0001,
          0.0001,
          0.0117,
          0.3072,
          0.7064,
          0.9088,
          0.9776
        ],
        "gev_grid_max_p": 0.9776,
        "gumbel_p": 0.0626,
        "naive_p": 0.0012,
        "reference_draws": 9999,
        "resolution": 0.0001,
        "gev_invalid_reference_fits": [
          0,
          0,
          0,
          0,
          0,
          0,
          0
        ],
        "gumbel_invalid_reference_fits": 0,
        "statistic_gev": 0.699278492249358,
        "statistic_gumbel": 0.48129490924614693,
        "gev_bonferroni_p": 1.0
      }
    }
  ],
  "reference_seed": 26012021,
  "station": "Kamloops",
  "climate_id": "1163781",
  "years": [
    1951,
    2023
  ],
  "reference_year": 2021,
  "complete_summers": 70,
  "excluded_years": [
    2019,
    2020,
    2022
  ],
  "record": {
    "value": 47.3,
    "year": 2021,
    "date": "2021-06-29"
  },
  "bootstrap": {
    "seed": 2026120201,
    "draws_per_model": 399,
    "nominal_level": 0.95,
    "minimum_retained_fraction": 0.9
  },
  "stationary_shape_profile": {
    "grid_shapes": [
      -0.45,
      -0.3,
      -0.15,
      0.0,
      0.15,
      0.3,
      0.45
    ],
    "relative_log_likelihood": [
      -31.312218411200007,
      -13.467323334528515,
      -0.3882648150202783,
      -2.181829114507167,
      -7.521401797794226,
      -13.716022448380357,
      -20.189988620872356
    ],
    "scipy_relative_log_likelihood": [
      -31.312218421488808,
      -13.467323341533813,
      -0.38826483794287014,
      -2.1818291444651834,
      -7.5214018163430865,
      -13.716022451067118,
      -20.189988624658127
    ],
    "MLE_shape": -0.11583064701337838,
    "reference_log_likelihood": -151.51925447313508
  },
  "independent_checks": {
    "lmoments3_cases": 28,
    "lmoments3_max_absolute_error": 1.6829117441830022e-06,
    "fixed_scale_gumbel": {
      "scale": 1.0,
      "direct": 0.014388593534779615,
      "identity": 0.014388593534779807,
      "absolute_error": 1.9255430583342559e-16
    },
    "stationary_shape_from_scipy_unconstrained_fit": -0.11584069377252112
  }
};
