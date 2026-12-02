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
          "status": "ok",
          "reason": null,
          "before": 41.585404474375245,
          "after": 41.06688188180325,
          "delta": 0.518522592571999,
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
            40.48256234180803,
            42.78586999902325
          ],
          "bootstrap_valid": 6399,
          "bootstrap_total": 6399,
          "paired_shift_interval": [
            0.1637941671597079,
            0.6493467757921144
          ],
          "paired_bootstrap_valid": 6399,
          "paired_bootstrap_total": 6399
        },
        {
          "id": "gev-lmom",
          "label": "GEV · L-moments",
          "status": "ok",
          "reason": null,
          "before": 41.01453849598295,
          "after": 40.22123034989674,
          "delta": 0.7933081460861998,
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
          "bootstrap_total": 0,
          "paired_shift_interval": null,
          "paired_bootstrap_valid": 0,
          "paired_bootstrap_total": 0
        },
        {
          "id": "gev-mle",
          "label": "GEV · Stationary MLE",
          "status": "ok",
          "reason": null,
          "before": 41.83923110034716,
          "after": 40.19936715242862,
          "delta": 1.6398639479185424,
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
            40.54999375307362,
            42.824684331193396
          ],
          "bootstrap_valid": 1599,
          "bootstrap_total": 1599,
          "paired_shift_interval": [
            0.17944971900055826,
            0.837114156960925
          ],
          "paired_bootstrap_valid": 1599,
          "paired_bootstrap_total": 1599
        },
        {
          "id": "gev-trend",
          "label": "GEV · Location trend",
          "status": "ok",
          "reason": null,
          "before": 42.54129327608653,
          "after": 40.72802206954347,
          "delta": 1.813271206543054,
          "parameters_before": {
            "location": 37.750857591667526,
            "scale": 1.9649810799892082,
            "shape": -0.13766475246876791,
            "slope": 0.24455360338644125
          },
          "parameters_after": {
            "location": 37.73775001502026,
            "scale": 1.8766490585128932,
            "shape": -0.47406950899706535,
            "slope": 0.1687436836069879
          },
          "endpoint_before": 52.024526375803134,
          "endpoint_after": 41.69634474194776,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            41.05891232580578,
            43.726762295881805
          ],
          "bootstrap_valid": 1599,
          "bootstrap_total": 1599,
          "paired_shift_interval": [
            0.1517555907588719,
            0.8883815317135089
          ],
          "paired_bootstrap_valid": 1599,
          "paired_bootstrap_total": 1599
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
          "status": "ok",
          "reason": null,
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
            41.701840421247425,
            44.611204618351046
          ],
          "bootstrap_valid": 6399,
          "bootstrap_total": 6399,
          "paired_shift_interval": [
            0.2046650911014672,
            0.8355627596760624
          ],
          "paired_bootstrap_valid": 6399,
          "paired_bootstrap_total": 6399
        },
        {
          "id": "gev-lmom",
          "label": "GEV · L-moments",
          "status": "ok",
          "reason": null,
          "before": 41.733360243121666,
          "after": 40.59676801924766,
          "delta": 1.1365922238740036,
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
          "bootstrap_total": 0,
          "paired_shift_interval": null,
          "paired_bootstrap_valid": 0,
          "paired_bootstrap_total": 0
        },
        {
          "id": "gev-mle",
          "label": "GEV · Stationary MLE",
          "status": "ok",
          "reason": null,
          "before": 43.08400293689084,
          "after": 40.56170581785779,
          "delta": 2.522297119033046,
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
            41.28332617996477,
            44.619742502554594
          ],
          "bootstrap_valid": 1599,
          "bootstrap_total": 1599,
          "paired_shift_interval": [
            0.2360405065813666,
            1.3695550365084677
          ],
          "paired_bootstrap_valid": 1599,
          "paired_bootstrap_total": 1599
        },
        {
          "id": "gev-trend",
          "label": "GEV · Location trend",
          "status": "ok",
          "reason": null,
          "before": 43.68290942435796,
          "after": 41.07377588821606,
          "delta": 2.609133536141902,
          "parameters_before": {
            "location": 37.750857591667526,
            "scale": 1.9649810799892082,
            "shape": -0.13766475246876791,
            "slope": 0.24455360338644125
          },
          "parameters_after": {
            "location": 37.73775001502026,
            "scale": 1.8766490585128932,
            "shape": -0.47406950899706535,
            "slope": 0.1687436836069879
          },
          "endpoint_before": 52.024526375803134,
          "endpoint_after": 41.69634474194776,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            41.80712950317951,
            45.31158994304567
          ],
          "bootstrap_valid": 1599,
          "bootstrap_total": 1599,
          "paired_shift_interval": [
            0.19030857035475227,
            1.3694216835771356
          ],
          "paired_bootstrap_valid": 1599,
          "paired_bootstrap_total": 1599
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
          "status": "ok",
          "reason": null,
          "before": 44.21731280097288,
          "after": 43.4401595214952,
          "delta": 0.7771532794776762,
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
            42.604113745329904,
            45.97950335647639
          ],
          "bootstrap_valid": 6399,
          "bootstrap_total": 6399,
          "paired_shift_interval": [
            0.23598586669906926,
            0.9751358247242382
          ],
          "paired_bootstrap_valid": 6399,
          "paired_bootstrap_total": 6399
        },
        {
          "id": "gev-lmom",
          "label": "GEV · L-moments",
          "status": "ok",
          "reason": null,
          "before": 42.16411209001305,
          "after": 40.79017286040317,
          "delta": 1.3739392296098796,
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
          "bootstrap_total": 0,
          "paired_shift_interval": null,
          "paired_bootstrap_valid": 0,
          "paired_bootstrap_total": 0
        },
        {
          "id": "gev-mle",
          "label": "GEV · Stationary MLE",
          "status": "ok",
          "reason": null,
          "before": 43.932578149140056,
          "after": 40.74666669912518,
          "delta": 3.1859114500148795,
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
            41.71097808950089,
            46.0954858137928
          ],
          "bootstrap_valid": 1599,
          "bootstrap_total": 1599,
          "paired_shift_interval": [
            0.27533926573441614,
            1.7988268986519182
          ],
          "paired_bootstrap_valid": 1599,
          "paired_bootstrap_total": 1599
        },
        {
          "id": "gev-trend",
          "label": "GEV · Location trend",
          "status": "ok",
          "reason": null,
          "before": 44.4473691622654,
          "after": 41.24921272583057,
          "delta": 3.1981564364348367,
          "parameters_before": {
            "location": 37.750857591667526,
            "scale": 1.9649810799892082,
            "shape": -0.13766475246876791,
            "slope": 0.24455360338644125
          },
          "parameters_after": {
            "location": 37.73775001502026,
            "scale": 1.8766490585128932,
            "shape": -0.47406950899706535,
            "slope": 0.1687436836069879
          },
          "endpoint_before": 52.024526375803134,
          "endpoint_after": 41.69634474194776,
          "support_ok": true,
          "withheld_support_ok": true,
          "interval": [
            42.2105862437762,
            46.567804321918445
          ],
          "bootstrap_valid": 1599,
          "bootstrap_total": 1599,
          "paired_shift_interval": [
            0.21200410564645666,
            1.7834589539634436
          ],
          "paired_bootstrap_valid": 1599,
          "paired_bootstrap_total": 1599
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
  "reference_sampling": "fixed_seed",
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
    "draws_by_estimator": {
      "lmom": 6399,
      "mle": 1599
    },
    "nominal_level": 0.95,
    "minimum_retained_fraction": 0.9,
    "paired_shift_target": "shift in an independent series under the fitted full model",
    "gumbel_50_seed_check": {
      "seeds": [
        1,
        2,
        3,
        4,
        5
      ],
      "by_draw_count": {
        "399": {
          "upper_endpoints_c": [
            44.513131748909174,
            44.70737488424786,
            44.49850459016544,
            44.528651138916004,
            44.878120861486366
          ],
          "span_c": 0.379616271320927
        },
        "1599": {
          "upper_endpoints_c": [
            44.566244420390426,
            44.58958404258436,
            44.66795480737135,
            44.485195831914346,
            44.736282374719025
          ],
          "span_c": 0.25108654280467846
        },
        "6399": {
          "upper_endpoints_c": [
            44.630222436949296,
            44.613458795725535,
            44.59618551220246,
            44.60586124312198,
            44.662026554721294
          ],
          "span_c": 0.0658410425188336
        }
      }
    }
  },
  "source_step_sensitivity": {
    "step_year": 2013,
    "step_search_bound_c": 14.5,
    "full": {
      "step_c": 2.52538772474095,
      "parameters": {
        "location": 36.869594565563915,
        "scale": 1.879400332072555,
        "shape": -0.170724121092577,
        "slope": 0.05951250315033388
      },
      "log_likelihood": -146.01459902609218,
      "trend_only_log_likelihood": -149.7681899829642
    },
    "withheld": {
      "step_c": 1.1513529634860067,
      "parameters": {
        "location": 37.262213605590645,
        "scale": 1.8296502604334743,
        "shape": -0.4611949779096316,
        "slope": 0.06920285578475555
      },
      "log_likelihood": -132.1086256021945,
      "trend_only_log_likelihood": -133.32023669061422
    },
    "periods": [
      {
        "period": 20,
        "full": 43.77358438435356,
        "withheld": 41.37250728466993,
        "shift": 2.401077099683633
      },
      {
        "period": 50,
        "full": 44.748591532265905,
        "withheld": 41.72469617155011,
        "shift": 3.023895360715798
      },
      {
        "period": 100,
        "full": 45.38402647591043,
        "withheld": 41.90531740198235,
        "shift": 3.47870907392808
      }
    ]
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
