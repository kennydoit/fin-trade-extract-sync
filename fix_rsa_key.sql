-- SAFE SQL Commands to Fix Authentication
-- Based on SPECIALKEYEVERYDAY user analysis

-- 1. Current status (from your CSV): RSA_PUBLIC_KEY = null
-- This is why JWT authentication fails!

-- 2. Set the RSA public key (SAFE - same key as your ETL)
ALTER USER SPECIALKEYEVERYDAY SET RSA_PUBLIC_KEY='MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAsi9XfanLimcecux5NhqocFjuBlssKfaCZVS2Si10HON2iBDUOUDO1ONGIyt3Mt9+rquhkq4s6P28ZOGw+sY6FXcOcd8U45gphVNlHoxKJGKFGniStNxhLo+dsKdOFEF3VH9aWkZPuzScM8O8unyQVDFYjHOPSNePsLejAPQENN1F4FwnB50yl2JByEHlIVV4EjJRkY9aAVavehoYs2ZsX/jGXRNpOsGaYIghIzc0TW13ZP+764TyBlFefoavMjM9kXASZjJn4qLF488EuJjctk+c5szLK/sAhNEbljwyNfj+xv6Xn5Z3FOO95+1YjGv4gXL9+0S8KLbvGcn2EXnJawIDAQAB';

-- 3. Verify the key was set correctly
DESCRIBE USER SPECIALKEYEVERYDAY;

-- 4. Optional: Check the fingerprint matches
SELECT RSA_PUBLIC_KEY_FP FROM INFORMATION_SCHEMA.USERS WHERE NAME = 'SPECIALKEYEVERYDAY';