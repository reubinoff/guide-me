import type { PlacesResponse } from '../types'

export const mockPlacesResponse: PlacesResponse = {
  query_location: {
    latitude: 31.775231,
    longitude: 35.231013,
  },
  query_address: 'Ha-Yehudim St 124, Jerusalem',
  radius_meters: 60,
  places: [
    {
      id: 1,  // Internal database ID
      place_id: 'ChIJ22Z1AcwpAxURvfR5WxkrUbI',  // Provider-specific ID
      provider: 'google',
      name: 'Caliph Omar',
      category: 'mosque',
      coordinates: {
        latitude: 31.775054,
        longitude: 35.231065,
      },
      address: 'Jerusalem',
      rating: 4.7,
      user_ratings_total: 12,
      distance_meters: 20.23,
      vicinity: 'Jerusalem',
      types: [
        'mosque',
        'tourist_attraction',
        'place_of_worship',
        'point_of_interest',
        'establishment',
      ],
      thumbnail_url:
        'https://places.googleapis.com/v1/places/ChIJ22Z1AcwpAxURvfR5WxkrUbI/photos/AWn5SU59rE5Tc_jgBjH0cvUl2nGKc67U3NS8wFjw0v0NOkGmW1-eCLCLt7j63mR4r7rvDGq_iqhjqIsMuEib6qYal2Ju1W8e9B111f6UhtGEVi6_zA_YxHdumGZ3PMK-qtj1jlCehQh-y7bfXuwJdY0xQYTxfGyIiiGNYiWdh_abiKsxohYPTZOhIxdri_r0_IqExw_Vea6Td37jU4RWjYD7_mZhHOe4IPWMH9-lLAfxuOQyDGCd8Zl0UnnSH6g7H74dtVB1pog6X00IVctQo9YUVEhAK6NjnyYVErc9vakzgBSj5AU6oyRL05jcPl6NMlWuEZjBSkUZS1R_zrL06N1Zr7bPL3Mf2FAqIPCjCMbjDs_Nlb-aPciMDky9VQxYBqMzNHIbZODoUvSItlq9kT4SMQJGVv9Ntbwveks0lLiQQVLHNA/media?maxWidthPx=400&key=AIzaSyD-y2Rj_VJu22Z3mbV05vS09wVUkK6SbnA',
    },
    {
      id: 2,
      place_id: 'ChIJnbbSqc4pAxURcbWgkR0TCPo',
      provider: 'google',
      name: 'Museum of Psalms מוזיאון התהלים',
      category: 'museum',
      coordinates: {
        latitude: 31.775323999999998,
        longitude: 35.230817,
      },
      address: 'Chabad 56, Jerusalem,the old city',
      rating: 3.9,
      user_ratings_total: 42,
      distance_meters: 21.24,
      vicinity: 'Chabad 56, Jerusalem,the old city',
      types: [
        'museum',
        'tourist_attraction',
        'art_gallery',
        'point_of_interest',
        'establishment',
      ],
      thumbnail_url:
        'https://places.googleapis.com/v1/places/ChIJnbbSqc4pAxURcbWgkR0TCPo/photos/AWn5SU46qweJbG5Dsbgi3jjKnXfBsdI8ax4axt4xzmYpg1uHnhcFpd5KQNrYltTxNYoKuKVoMbNYMB9m5WjH9w9qIdhjA2AklR1Le_8g0ZNuKUan1G1-Y0E2xB2D1Ee4vPkQVO16GBl7Qt8edO62qsbzMOda1Wd9zhFko9LHkUeDrJJfYSLOCvfCSL2iLUsb_E3Pm1uJV93-BMago5WPphd_YoJPVLq8tf_cL75Bfzhp9pn4_7iB_M8H47UHzQKpF_RdjY4zVklpZpWuJIeFm7XkxCgNSBCfiY3yruKknRSqIaPR64FyJuPoi-bm-HqBkfgV-xB_FCg_EHEvNNlraVIskrMkngi9Fs-CJIJTOhbtlF7AngCgH-P13Ay_hZEVaquBXNaGwVZKrd1VFhL7rfm2XYMq-rtPeDOob3Et-p_SHtHXgNfh/media?maxWidthPx=400&key=AIzaSyD-y2Rj_VJu22Z3mbV05vS09wVUkK6SbnA',
    },
    {
      id: 3,
      place_id: 'ChIJ4527q84pAxURdxhhvEGWKno',
      provider: 'google',
      name: 'בית כנסת החורבה - Hurva Synagogue',
      category: 'synagogue',
      coordinates: {
        latitude: 31.775461,
        longitude: 35.231062,
      },
      address: 'Jerusalem',
      rating: 4.7,
      user_ratings_total: 1388,
      distance_meters: 25.92,
      vicinity: 'Jerusalem',
      types: [
        'synagogue',
        'tourist_attraction',
        'place_of_worship',
        'point_of_interest',
        'establishment',
      ],
      thumbnail_url:
        'https://places.googleapis.com/v1/places/ChIJ4527q84pAxURdxhhvEGWKno/photos/AWn5SU6-6_zIwjzesQDg5hkoIGLk7vO-p_4oqFieLSiCUp0e53GZyOrq9KDf5eA2zk4rQ5FiWm_pZ7ycXcAJCCKkhkd08sUu-I-QIlDHzAWOnZauAljFO6WeqfEv_-IdtIIeS9MiyYlgYbQnY82atB3IHJNHcW1lIYVuMp937HBJioH7waB54xt2jt1v_Y0nVj0EDsoDWJFfimBkhAmqckVcr_IntbdLWqccRKeYwh5UuL8D9GKEg4gaiLaVZ1qktja0WsDE8QT9btLC1NoOgxnILXVoRko6JOP6QC-yitqlGJmuhm0FTnOu7KppUgpURhVnpmtYRlxqkrLJstcin_yj2dokxKXDdrksPJ2CR4SxK8p597q3Y_qw3KmGuH0JqChW8wsvJwoMTER7N0AsgrN53KX6iCOrO19ysRUIV23xH3_OExfE/media?maxWidthPx=400&key=AIzaSyD-y2Rj_VJu22Z3mbV05vS09wVUkK6SbnA',
    },
    {
      id: 4,
      place_id: 'ChIJsQ_bA8wpAxURIhyQE_irTbQ',
      provider: 'google',
      name: 'Cardo',
      category: 'museum',
      coordinates: {
        latitude: 31.775668300000003,
        longitude: 35.2309966,
      },
      address: 'הקארדו, Jerusalem',
      rating: 4.5,
      user_ratings_total: 1613,
      distance_meters: 48.51,
      vicinity: 'הקארדו, Jerusalem',
      types: ['museum', 'point_of_interest', 'establishment'],
      thumbnail_url:
        'https://places.googleapis.com/v1/places/ChIJsQ_bA8wpAxURIhyQE_irTbQ/photos/AWn5SU5148w_zWhWSUnfK1m162fEcLQ6E70oDDj6GxVn1QQy_hMxbDM-wKxiMEVSWiNZY8NhfMlkoW15-RyXX-imUR9Evve6gpKaqSqNHxvnCx85yHIdh3_XA2aHVSVJ1CFutaCVCcN8dOt1wYwpdUagGGP8TeLAFGKbcfvZlO6uVQ13pZ3btBY-jwaHLVhC93AP5Ff7nAiSU8xC3ziE5Lk0YhZA1_5Hnam7jhDxuweFVUTukjCUyDvmnPIBicc0KrvhNOcPPiW16ccgFubok2yypXLmdhGxRTS9zAJ5Bu0cojX7ug/media?maxWidthPx=400&key=AIzaSyD-y2Rj_VJu22Z3mbV05vS09wVUkK6SbnA',
    },
  ],
  total_found: 4,
}
