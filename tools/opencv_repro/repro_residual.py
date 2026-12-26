"""OpenCV QRCodeDetector の残り2原因の再現(OpenCVとNumPyのみ)。 python repro_residual.py
A: 復号前の適応的二値化(窓83px)で大きな黒ベタが白抜けする。
B: 短辺512px超の画像で、フル解像度の検出結果を捨てて縮小画像で再探索し失敗する。"""
import base64, os, zlib
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
import cv2
import numpy as np

A_SIZE, A_DATA = 97, (
        "eNo9lGtIFFEUx8/dh7M+clao3FIasaCyLxbSA6JZyBDtpbF9KSNLKE17QAg9d0bDsGRbQ4nowVZaiIVoIYZQjQ+IoPKDSUFC"
        "a0VFD7CEmGqa27l37zQfZn73cl73nP8dG5yHPBosPzZLTyxKD7RtGclJcE1/6GqvMJr1+qZrUkYjEyDla+a4MhIEKARIln53"
        "/X9s6G6o9wNkMI8/rT1TaMx8tsKac4ucdJ7Gv6scTm5YUaE7i7pAOCjQtW7sVb6zf3tfuMnhrOV9OtCfnHc2P5ySKJ1CzFn9"
        "IbNFppQi+9Oa66sU5DiAL/KgOl9FxkLSTg8YQcbMqLJ72qcxNnAROTaTMxrB8Y1VnG0gsOd6uUZNDKsTvSB0RENjDaMGk+4P"
        "aVQHCR0qki6t0f6iH7UApB+5mo2sYAbiPqAyltDJV3NDtVijWa1zI5xBY705H7PYJ2aD2RGO2dhPTxGFwpSHUTsPu3CdGnmp"
        "80btpejrp/EML/1I+QxUUz71dgUNsECyBeTZWtrJWMKU96spb5cbSzwcoiO8V8jZJh3mrMVhtqG856xiRXOUKT4D2QTSHjVB"
        "BCK75F9+HgiDbpAsHpTg0Vqn7cSc8GiZRyk4QV0mbRFB3dl3NIOzYpIzfeokiEqHO2O/dJEgWLLe0hMJCNk0aCfESIm+/RQV"
        "rOtbJqghTlCxoEl7r4tk6XfVHyJxcEYgZhmJxH4vXWgfFC1qeDxG25hMFSut+PNiOnQNIE+xXB1llvadyVSx3RkqzobNIIoz"
        "uDUg88zsLU9U8syMk/vrucwYSycvaBYfsg7u9m3sw5nsD29mklPZRunZaVQQMJXA7iefUIsEVQT+ZdujXIFs39VydVSwJ2VG"
        "ca9g4jl0xdCEDdn77rciJAtPvx12O3zDKmBGvGdLqgoNFClXFbzp8sMjeo1hoKP2IrjSE/OEwBHnDhX390nOpfOO1vY4lw58"
        "OzY4TEqeHy119v9kvVgpbrIJWm6QyZS1Vb33cj6TKWurv0iqK2Myxbam3umJHEz8KuTG8bLaAhEn6ctl45Bgt7fjREhw0P7/"
        "DyBx/R/smYnA")
B_SIZE, B_DATA = 137, (
        "eNpV0Ylb0nkCx3HNA1In8SjH1MykeRxiPCprl57JMQVsSstqpsZxDcPIPAIlf6aIOMl6JduqTMzQISbjQT/UFMXywBTvM2fV"
        "vJgOV/NOjSxQZ7+YOzv7+Qtez/uzdutsRNHgJ5Qtg9vKF7v8TWVPSEdR1epn33/1ouLNt3uXAnqu/NIwoDVkY5QWkSFmbUvU"
        "eiAlZLmnDTGr7VIHjEz6uaOuw/lBvz+e562Zz304fZ51gcCf2cr2P98hsxFvaY7W8w2DfkaoRP+/Ne25URv95/jwXzPYoW89"
        "g5laOFi9MjAsG0t3q31+Y0bx41KL8Z7KATipzIJ047sPPEeDZMEbdEoAUyWupA3HiAJjim/lZL6YTmDq6HsfaumXsdwTTJQv"
        "WwWNzKp4lDw0yaHx6yvlHONIxl26IdUgGlmY/dlDe3+G4r7DP8ZtmwYQX1bxBysO4UMr5xQ1iJ7JcLME9qU6SXCUbSZWZTTQ"
        "zhlLz6sdy4QVfedaEHsqJwqSyhCCG34fshxxzYJFAGGo4BLa99cw5BhpvwbCjtfRxxsCSJw7+w8IJD+WhJS3ha1D7tDbqTiG"
        "A4C4fITcHHdr6tZ2/ROE2DN5EVUCIGwAsYVVK9Jh2TinuHYsa0bR976DuEe+DGeUIeBjfh/MHHHE+6XoKQJjCi6JrLqGeRAj"
        "nSo0fbGQwtQl4Dd/2i/zdGe7KFWtxY1M2RokVych19rCZBydyGth9FYA0S3I3upif0rVct+pedztQLe2zWP+SMUhAiZ3XnGU"
        "2PPjRVQe+1K7bnCULABmjEiHB8c58GF2xsxQX0oXYjppGa4qQwiPxarssTgnwaLuCoGhxoIiwZiymIMvC0pfjKUwN4EiBQrZ"
        "cXe2lfJlS00js+ZbqFGHjRxrw1ZqIDC9nYxjeBZmb3U1A5A8p4lxt4cAUrV9RGIPILNTALL1F1QFO78dEaaBXJZLhwabOJLD"
        "8oxZ/76WLsT89WWY8QohPBGisi/SQHQA5LY5gJAARLpYUPo8L4W5ay/esNBPA7EAkFUAOQU1bpIjZ9qwtQCChOkNoIjnQrYl"
        "gCy25LEmxv9aDiBZ259JyAQ4d7bpKLF3225URQWA+EdVB8BUAHlG4UjQnhnh1n2pPojnGsgSgGBU5EycU+6iRTyBkd1RQlfv"
        "xKjJ0rVC0xmTFCaWgje0jJV5EsA1orahRuZjAdQo6kCKWmERh0izDqM/2QEgymwT1yz/yLV8APnLarc2i7e9W2JPnMmdlU8S"
        "e4d2o0or8uuTwyDrs7DTfunQGwpHjJZnzVr/65EXos5xGfZbQhQYh6hy+TipINPCk8BIPF5CO0Tas4csnSvYNGOcwvwiD284"
        "GSIbI7A/V+Laer9h1gogeWkH8qdWWMxB0Eyx9CddOIZAmW3lmnUusiU/Tm/c4W/d2jq87e377YlhAPKa2K+BHPgIOQ07uR5U"
        "LAKIrjxr8n8QNSLFNuS9QAPptfCkMK77lATvI2FEGsiudYgQrwMgaH0AwbT1ejPXct7VSzqQlakAYkgzRdOfzkHXcpTZhnq8"
        "c5Fd+XGIcWd8u1YigGDtiGGCfzdNEhVDFqi9UH59IhVAsI77pSMqaL3IvM2ZR16edY7RRQHq5hS3C+9z+Y/LBWUWuhSyvk9P"
        "sD0F84BcDoqEGf8UdUUDuSxDgyKuKlF3Z4zsxVz9SmdKbarYSUw8aR4U0bAj9hpeaWuix/M/NSWNzx93EXdrTfNih2A7SvXD"
        "2WZLYgDBAuUC8eQeVLz5CZHjivROLcQpFo4ACH71ZHNdZvS9cHVyquyCuoFfMS94xaNRyFY+b0J1KJhhcvn1gm0zzgCCjtKy"
        "vCx7Rkg+9A6d9pt3TOWTuQZuZ4okVezAuUmyEUbUK2LPFSpt3fR4o/U+UtalcRdlNyqHF9uJtXOX5ITLPycG9Fp8qg3xOj2o"
        "0bRTXzutFN/hQhwZeiTLyeZMp9dyXSb93kX13wFkuIFfOy+c1kBs1yG7NBARgNyOCl+HVGkgSg0k8JH7XC63M00DSddAyusD"
        "YoMLleYbkPiJfwIIMofH9P4vJA5AUNoQ95MNyJ0NyOhpJ5uTGsj9iB0X1Tkfi9RoIMGUXFufsen1IpJN65Dd4Wh6AijSQ0iO"
        "AZBBb99H7lOhoEhpqniz0U2SrbAGQIIAJA5ANsVLWRNcl9UuIxmPeQK283j7MLzRkhHQZOFsAnHRHtQolF+bI/zAegqqxghH"
        "/YptfMXHo+uaaIoIdY4RK3DJjF/TnD/Ni2d5GHeNdb+6BKvJksOiAzOGvCiykJ6w+XJcGCE5XolN6zsRUfvDVGh6ZysyVWyW"
        "nkgynahpKIolxSjNLfV4/Ud8pDHJXGdxl0Enj0nA2uGv5obLUxkBOAtnJMTVb6BGo071OqKnrV9D1ZXC0ZM3bXy9vfbVhdAU"
        "seocXVngQhb/7jHhLO8My8Oga0zscQkmkyVeooMrf4bciFd+wd+A3NFACgEkaAPCBBA8F0AG1iEKg3YAMdoJIFfWIWbOhgCy"
        "RD34EaL7OrK6Ej16kmfj2+m176sQWq8G4ha4cJtfY7gB6Q4Se1A1EAfRwRFD3lWysCzBMlBTxGd1HeL4B0QnPTEYQLqLQkhM"
        "yNzSHUDuPY3hcSNBkfZ3q4QtOxuvVoXLOQwfnJWzDsVcfxFAVL8WrU3rxkPVMsno2eWfI1a16AlNtF4XAGEFLlgN1jT/zuFh"
        "WB64piBRLhV+cGQ/poc44jtwNY609MP2wDhPqNl3Wsz/rTjC6VVa6Gpna3xGqvHdgeAvETUtPiGkhXfm5t7coSNTT6POc6PO"
        "+Bg8vbXqn76z7hvd8OYcxol+K+dtkDliH3W/+9pp8dC07sqBagGARFtGvNX6D+RasHo=")

def image(n, data, scale):
    bits = np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(data)), np.uint8))[:n * n].reshape(n, n)
    return ((1 - np.pad(bits, 4)) * 255).astype(np.uint8).repeat(scale, 0).repeat(scale, 1)

def corners(n, scale):
    a, e = 4 * scale, 4 * scale + n * scale - 1
    return np.float32([[a, a], [e, a], [e, e], [a, e]]).reshape(1, 4, 2)

def decode(n, data, scale):
    return cv2.QRCodeDetector().decode(image(n, data, scale), corners(n, scale))[0]

if __name__ == "__main__":
    print("OpenCV", cv2.__version__)
    print("A (Version 20-L, exact corners given)")
    for scale in (5, 8):
        print(f"  scale {scale}: decoded={bool(decode(A_SIZE, A_DATA, scale))}")
    print("B (Version 30-H, 8 px/module)")
    print("  detect() =", bool(cv2.QRCodeDetector().detect(image(B_SIZE, B_DATA, 8))[0]))
    print("  decode() with exact corners =", bool(decode(B_SIZE, B_DATA, 8)))
