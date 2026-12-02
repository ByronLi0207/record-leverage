window.recordLeverageStudy = {
  "settings": {
    "seed": 20261202,
    "annual_blocks": 70,
    "reference_runs": 8191,
    "evaluation_runs": 6000,
    "alpha": 0.05,
    "periods": [
      20,
      50,
      100
    ],
    "shape_grid": [
      -0.45,
      -0.3,
      -0.15,
      0.0,
      0.15,
      0.3,
      0.45
    ],
    "shape_midpoints": [
      -0.375,
      -0.225,
      -0.075,
      0.075,
      0.225,
      0.375
    ],
    "stress_shape": -0.3,
    "warming_span": 2.0,
    "latent_ar1": 0.55,
    "shock_index_zero_based": 35,
    "shocks": [
      1.0,
      2.0,
      4.0,
      6.0
    ],
    "matched_example_tolerance": 0.05
  },
  "gumbel_50": {
    "matched": {
      "rate": 0.048666666666666664,
      "mcse": 0.002777835554954679,
      "rejects": 292,
      "attempted": 6000
    },
    "arbitrary_year_reference": {
      "rate": 0.9955,
      "mcse": 0.0008640746495529142,
      "rejects": 5973,
      "attempted": 6000
    }
  },
  "power_gev_50": [
    {
      "shock": 0.0,
      "record_selected_rate": null,
      "grid_D50": {
        "rate": 0.0,
        "mcse": 0.0,
        "rejects": 0,
        "attempted": 6000
      },
      "D50_alerts": 273,
      "D50_support_conflicts": 21,
      "D50": 0.0455,
      "max": 0.042833333333333334,
      "gap": 0.0475,
      "D50_mcse": 0.0026904073421448035,
      "max_mcse": 0.0026140211325621455,
      "gap_mcse": 0.0027460198469785317
    },
    {
      "shock": 1.0,
      "record_selected_rate": 0.13916666666666666,
      "grid_D50": {
        "rate": 0.0,
        "mcse": 0.0,
        "rejects": 0,
        "attempted": 6000
      },
      "D50_alerts": 436,
      "D50_support_conflicts": 46,
      "D50": 0.07266666666666667,
      "max": 0.06833333333333333,
      "gap": 0.06983333333333333,
      "D50_mcse": 0.0033512739424041474,
      "max_mcse": 0.003257398985102707,
      "gap_mcse": 0.0032903049222650295
    },
    {
      "shock": 2.0,
      "record_selected_rate": 0.44916666666666666,
      "grid_D50": {
        "rate": 0.0,
        "mcse": 0.0,
        "rejects": 0,
        "attempted": 6000
      },
      "D50_alerts": 1443,
      "D50_support_conflicts": 258,
      "D50": 0.2405,
      "max": 0.22433333333333333,
      "gap": 0.22816666666666666,
      "D50_mcse": 0.005517543988648089,
      "max_mcse": 0.005385286883241674,
      "gap_mcse": 0.005417666147104441
    },
    {
      "shock": 4.0,
      "record_selected_rate": 0.967,
      "grid_D50": {
        "rate": 0.0,
        "mcse": 0.0,
        "rejects": 0,
        "attempted": 6000
      },
      "D50_alerts": 5263,
      "D50_support_conflicts": 1572,
      "D50": 0.8771666666666667,
      "max": 0.8566666666666667,
      "gap": 0.866,
      "D50_mcse": 0.004237635062853564,
      "max_mcse": 0.004523805346698155,
      "gap_mcse": 0.004397802481543102
    },
    {
      "shock": 6.0,
      "record_selected_rate": 1.0,
      "grid_D50": {
        "rate": 0.0,
        "mcse": 0.0,
        "rejects": 0,
        "attempted": 6000
      },
      "D50_alerts": 5998,
      "D50_support_conflicts": 1813,
      "D50": 0.9996666666666667,
      "max": 0.9991666666666666,
      "gap": 0.9995,
      "D50_mcse": 0.00023566297341124872,
      "max_mcse": 0.0003725226813875249,
      "gap_mcse": 0.0002886029567877944
    }
  ],
  "matched_examples": [
    {
      "trial": 4320,
      "record_height": 2.9268695786009093,
      "standardized_maximum": 3.1778710207837864,
      "standardized_top_two_gap": 0.3026998890093369,
      "D50": 0.18361034429940348,
      "fitted_shape_full": -0.08643784095825871,
      "fitted_shape_omit": -0.10460235792029685,
      "D50_known_shape_p": 0.1815185546875,
      "maximum_known_shape_p": 0.0516357421875,
      "gap_known_shape_p": 0.3350830078125
    },
    {
      "trial": 4676,
      "record_height": 2.9052015124510895,
      "standardized_maximum": 3.1293542908828242,
      "standardized_top_two_gap": 0.2985345186482289,
      "D50": 0.2377701161954464,
      "fitted_shape_full": -0.2632920174154938,
      "fitted_shape_omit": -0.3182944802744645,
      "D50_known_shape_p": 0.037353515625,
      "maximum_known_shape_p": 0.0638427734375,
      "gap_known_shape_p": 0.3409423828125
    }
  ],
  "readme_numbers": {
    "range_known_shape_gev_D": [
      0.044,
      0.05266666666666667
    ],
    "max_grid_envelope_at_midpoints_D50": 0.024
  },
  "stationary_gev": [
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.0515,
      "mcse": 0.002853294879024365,
      "rejects": 309,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.050333333333333334,
      "mcse": 0.0028225251368496525,
      "rejects": 302,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.050666666666666665,
      "mcse": 0.0028313587890962514,
      "rejects": 304,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.022833333333333334,
      "mcse": 0.001928383270264767,
      "rejects": 137,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.022833333333333334,
      "mcse": 0.001928383270264767,
      "rejects": 137,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.019166666666666665,
      "mcse": 0.0017700897131480633,
      "rejects": 115,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.017333333333333333,
      "mcse": 0.0016848782789313935,
      "rejects": 104,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.45,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.006666666666666667,
      "mcse": 0.0010505730358731388,
      "rejects": 40,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.044,
      "mcse": 0.0026477663542440193,
      "rejects": 264,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.04633333333333333,
      "mcse": 0.002713747579625991,
      "rejects": 278,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.047,
      "mcse": 0.0027322457185741302,
      "rejects": 282,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.014666666666666666,
      "mcse": 0.0015519641080233113,
      "rejects": 88,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.06666666666666667,
      "mcse": 0.003220305943597653,
      "rejects": 400,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.059333333333333335,
      "mcse": 0.0030499423188231197,
      "rejects": 356,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.0565,
      "mcse": 0.002980708808320598,
      "rejects": 339,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.375,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.034333333333333334,
      "mcse": 0.0023506933571308826,
      "rejects": 206,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.047,
      "mcse": 0.0027322457185741302,
      "rejects": 282,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.0455,
      "mcse": 0.0026904073421448035,
      "rejects": 273,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.04583333333333333,
      "mcse": 0.002699772795653025,
      "rejects": 275,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.017333333333333333,
      "mcse": 0.0016848782789313935,
      "rejects": 104,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.09066666666666667,
      "mcse": 0.003706890480852791,
      "rejects": 544,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.0835,
      "mcse": 0.0035713617850898277,
      "rejects": 501,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.079,
      "mcse": 0.0034823124500825598,
      "rejects": 474,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.3,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.05216666666666667,
      "mcse": 0.002870694037904294,
      "rejects": 313,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.050166666666666665,
      "mcse": 0.00281809546272603,
      "rejects": 301,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.049833333333333334,
      "mcse": 0.0028092102158857814,
      "rejects": 299,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.049666666666666665,
      "mcse": 0.002804754561124404,
      "rejects": 298,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.017666666666666667,
      "mcse": 0.0017007133579548099,
      "rejects": 106,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.084,
      "mcse": 0.003581061295202862,
      "rejects": 504,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.07866666666666666,
      "mcse": 0.0034755868142953505,
      "rejects": 472,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.0745,
      "mcse": 0.003389929940279002,
      "rejects": 447,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.225,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.046,
      "mcse": 0.0027044407924744812,
      "rejects": 276,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.04933333333333333,
      "mcse": 0.002795816981240473,
      "rejects": 296,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.0485,
      "mcse": 0.0027733178084501362,
      "rejects": 291,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.0485,
      "mcse": 0.0027733178084501362,
      "rejects": 291,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.021833333333333333,
      "mcse": 0.0018866477717938805,
      "rejects": 131,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.07366666666666667,
      "mcse": 0.0033724345530810255,
      "rejects": 442,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.06816666666666667,
      "mcse": 0.003253715113072599,
      "rejects": 409,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.06466666666666666,
      "mcse": 0.0031750298919561077,
      "rejects": 388,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": -0.15,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.0385,
      "mcse": 0.0024838729838701497,
      "rejects": 231,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.0515,
      "mcse": 0.002853294879024365,
      "rejects": 309,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.050333333333333334,
      "mcse": 0.0028225251368496525,
      "rejects": 302,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.0485,
      "mcse": 0.0027733178084501362,
      "rejects": 291,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.020166666666666666,
      "mcse": 0.0018147530696223395,
      "rejects": 121,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.057666666666666665,
      "mcse": 0.0030094634688546014,
      "rejects": 346,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.052833333333333336,
      "mcse": 0.00288796272546993,
      "rejects": 317,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.048666666666666664,
      "mcse": 0.002777835554954679,
      "rejects": 292,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": -0.075,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.026333333333333334,
      "mcse": 0.002067199752035302,
      "rejects": 158,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.04883333333333333,
      "mcse": 0.002782344301989748,
      "rejects": 293,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.048666666666666664,
      "mcse": 0.002777835554954679,
      "rejects": 292,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.04933333333333333,
      "mcse": 0.002795816981240473,
      "rejects": 296,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.021833333333333333,
      "mcse": 0.0018866477717938805,
      "rejects": 131,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.042166666666666665,
      "mcse": 0.00259450184328607,
      "rejects": 253,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.03666666666666667,
      "mcse": 0.0024263217093034133,
      "rejects": 220,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.033666666666666664,
      "mcse": 0.002328562583162347,
      "rejects": 202,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.0,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.018166666666666668,
      "mcse": 0.001724173178119921,
      "rejects": 109,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.04933333333333333,
      "mcse": 0.002795816981240473,
      "rejects": 296,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.048,
      "mcse": 0.0027597101297056545,
      "rejects": 288,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.048,
      "mcse": 0.0027597101297056545,
      "rejects": 288,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.01633333333333333,
      "mcse": 0.0016363860361355014,
      "rejects": 98,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.03133333333333333,
      "mcse": 0.0022491315196298753,
      "rejects": 188,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.025666666666666667,
      "mcse": 0.002041563489456422,
      "rejects": 154,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.021833333333333333,
      "mcse": 0.0018866477717938805,
      "rejects": 131,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.075,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.008166666666666666,
      "mcse": 0.0011618930115851332,
      "rejects": 49,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.051333333333333335,
      "mcse": 0.0028489244234219994,
      "rejects": 308,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.050666666666666665,
      "mcse": 0.0028313587890962514,
      "rejects": 304,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.051166666666666666,
      "mcse": 0.0028445456253705643,
      "rejects": 307,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.02,
      "mcse": 0.0018073922282301278,
      "rejects": 120,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0003333333333333333,
      "mcse": 0.0002356629734112617,
      "rejects": 2,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.00016666666666666666,
      "mcse": 0.00016665277719902586,
      "rejects": 1,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.0235,
      "mcse": 0.0019556648485873035,
      "rejects": 141,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.019,
      "mcse": 0.0017625265955440218,
      "rejects": 114,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.014833333333333334,
      "mcse": 0.0015606251715020894,
      "rejects": 89,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.15,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.0055,
      "mcse": 0.0009547905529486558,
      "rejects": 33,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.05216666666666667,
      "mcse": 0.002870694037904294,
      "rejects": 313,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.052333333333333336,
      "mcse": 0.002875023349341577,
      "rejects": 314,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.05216666666666667,
      "mcse": 0.002870694037904294,
      "rejects": 313,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.019,
      "mcse": 0.0017625265955440218,
      "rejects": 114,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0028333333333333335,
      "mcse": 0.0006862100693368317,
      "rejects": 17,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0023333333333333335,
      "mcse": 0.0006228815950736396,
      "rejects": 14,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.0015,
      "mcse": 0.0004996248592694322,
      "rejects": 9,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0003333333333333333,
      "mcse": 0.0002356629734112617,
      "rejects": 2,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.018166666666666668,
      "mcse": 0.001724173178119921,
      "rejects": 109,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.012666666666666666,
      "mcse": 0.0014437348684472402,
      "rejects": 76,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.009166666666666667,
      "mcse": 0.0012303548870745173,
      "rejects": 55,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.225,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.002,
      "mcse": 0.000576772629956265,
      "rejects": 12,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.05266666666666667,
      "mcse": 0.0028836576567757627,
      "rejects": 316,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.051666666666666666,
      "mcse": 0.002857657030454093,
      "rejects": 310,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.051666666666666666,
      "mcse": 0.002857657030454093,
      "rejects": 310,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.018833333333333334,
      "mcse": 0.0017549282458688012,
      "rejects": 113,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.011333333333333334,
      "mcse": 0.0013665582612832434,
      "rejects": 68,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.009666666666666667,
      "mcse": 0.001263145691136631,
      "rejects": 58,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.008833333333333334,
      "mcse": 0.0012079807914832888,
      "rejects": 53,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.0033333333333333335,
      "mcse": 0.0007441126955668098,
      "rejects": 20,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.020666666666666667,
      "mcse": 0.0018366434763609565,
      "rejects": 124,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.016666666666666666,
      "mcse": 0.0016527194200715019,
      "rejects": 100,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.014333333333333333,
      "mcse": 0.0015344862815118772,
      "rejects": 86,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.3,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.004333333333333333,
      "mcse": 0.000847993273907637,
      "rejects": 26,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.051,
      "mcse": 0.0028401584462842914,
      "rejects": 306,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.050666666666666665,
      "mcse": 0.0028313587890962514,
      "rejects": 304,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.0505,
      "mcse": 0.002826946232244257,
      "rejects": 303,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.018,
      "mcse": 0.0017163915637173235,
      "rejects": 108,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.025666666666666667,
      "mcse": 0.002041563489456422,
      "rejects": 154,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.024,
      "mcse": 0.001975854245636555,
      "rejects": 144,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.023,
      "mcse": 0.0019352433094230468,
      "rejects": 138,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.009333333333333334,
      "mcse": 0.0012413851284098086,
      "rejects": 56,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.028333333333333332,
      "mcse": 0.0021420611396330233,
      "rejects": 170,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.024833333333333332,
      "mcse": 0.0020090063418221164,
      "rejects": 149,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.0235,
      "mcse": 0.0019556648485873035,
      "rejects": 141,
      "attempted": 6000
    },
    {
      "scenario": "stationary_midpoint",
      "generating_shape": 0.375,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.009333333333333334,
      "mcse": 0.0012413851284098086,
      "rejects": 56,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "known_shape",
      "statistic": "D20",
      "rate": 0.0455,
      "mcse": 0.0026904073421448035,
      "rejects": 273,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.04616666666666667,
      "mcse": 0.00270909903705874,
      "rejects": 277,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "known_shape",
      "statistic": "D100",
      "rate": 0.04583333333333333,
      "mcse": 0.002699772795653025,
      "rejects": 275,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "known_shape",
      "statistic": "scan",
      "rate": 0.020166666666666666,
      "mcse": 0.0018147530696223395,
      "rejects": 121,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "grid_envelope",
      "statistic": "D20",
      "rate": 0.0455,
      "mcse": 0.0026904073421448035,
      "rejects": 273,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.04616666666666667,
      "mcse": 0.00270909903705874,
      "rejects": 277,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "grid_envelope",
      "statistic": "D100",
      "rate": 0.04583333333333333,
      "mcse": 0.002699772795653025,
      "rejects": 275,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "grid_envelope",
      "statistic": "scan",
      "rate": 0.020166666666666666,
      "mcse": 0.0018147530696223395,
      "rejects": 121,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "rounded_fit_shape",
      "statistic": "D20",
      "rate": 0.04683333333333333,
      "mcse": 0.002727635490744753,
      "rejects": 281,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.047,
      "mcse": 0.0027322457185741302,
      "rejects": 282,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "rounded_fit_shape",
      "statistic": "D100",
      "rate": 0.04633333333333333,
      "mcse": 0.002713747579625991,
      "rejects": 278,
      "attempted": 6000
    },
    {
      "scenario": "stationary_grid",
      "generating_shape": 0.45,
      "reference": "rounded_fit_shape",
      "statistic": "scan",
      "rate": 0.020166666666666666,
      "mcse": 0.0018147530696223395,
      "rejects": 121,
      "attempted": 6000
    }
  ],
  "stress_gev_50": [
    {
      "scenario": "warming",
      "generating_shape": -0.3,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.0925,
      "mcse": 0.003740404389902247,
      "rejects": 555,
      "attempted": 6000
    },
    {
      "scenario": "warming",
      "generating_shape": -0.3,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "warming",
      "generating_shape": -0.3,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.11316666666666667,
      "mcse": 0.004089824206128796,
      "rejects": 679,
      "attempted": 6000
    },
    {
      "scenario": "serial",
      "generating_shape": -0.3,
      "reference": "known_shape",
      "statistic": "D50",
      "rate": 0.049,
      "mcse": 0.002786844093235214,
      "rejects": 294,
      "attempted": 6000
    },
    {
      "scenario": "serial",
      "generating_shape": -0.3,
      "reference": "grid_envelope",
      "statistic": "D50",
      "rate": 0.0,
      "mcse": 0.0,
      "rejects": 0,
      "attempted": 6000
    },
    {
      "scenario": "serial",
      "generating_shape": -0.3,
      "reference": "rounded_fit_shape",
      "statistic": "D50",
      "rate": 0.06783333333333333,
      "mcse": 0.0032463305495646984,
      "rejects": 407,
      "attempted": 6000
    }
  ]
};
