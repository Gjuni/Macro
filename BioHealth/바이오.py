import os
import re
import time

from dotenv import load_dotenv
from selenium import webdriver
from selenium.common.exceptions import InvalidSessionIdException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


LOGIN_URL = "https://portal.biocoss.ac.kr/login"
ST_URL = "https://portal.biocoss.ac.kr/st/"
LOGIN_SUBMIT_SELECTOR = (
    "#wrap_login > div > div.login_box_guide01 > div > div.btn_login_submit > button"
)

COURSE_LIST_WRAP = "#container_main > div > div.main_left01 > div.main_box02 > div"
RESULT_CARD_SELECTOR = "div[id^='result-']"

# 사용자 요청: 실행 시 이 버튼을 눌러 음소거
FIXED_MUTE_SELECTOR = (
    "#vjs_video_10388 > div.vjs-control-bar > "
    "div.vjs-volume-panel.vjs-control.vjs-volume-panel-horizontal"
)
FALLBACK_MUTE_SELECTOR = ".vjs-volume-panel.vjs-control.vjs-volume-panel-horizontal"

POPUP_PROGRESS_TOTAL_SELECTOR = (
    "div.layer_movie_left div.layer_movie_txt01 ul > li:nth-child(1) > span"
)
POPUP_PROGRESS_CURRENT_SELECTOR = (
    "div.layer_movie_left div.layer_movie_txt01 ul > li:nth-child(1) > span > em"
)
POPUP_WEEK_ITEM_SELECTOR = "div.layer_movie_right div > ul > li"
COMPLETE_CONFIRM_SELECTOR = (
    "body > div.p-dialog-mask.p-component-overlay.p-component-overlay-enter > "
    "div > div.layer_btn_guide > button.ly_btn_style.btn_black"
)
GUIDE_TEXT_SELECTOR = (
    "body > div.p-dialog-mask.p-component-overlay.p-component-overlay-enter > "
    "div > div > div.layer_box_guide03 > div > p"
)
HOME_LOGO_IMG_SELECTOR = "#wrap > header > h1 > a > img"
HOME_LOGO_LINK_SELECTOR = "#wrap > header > h1 > a"
COURSE_STRONG_LIST_SELECTOR = (
    "#container_main > div > div.main_left01 > div.main_box02 > div > "
    "div > a > span:nth-child(1) > strong"
)
CURRENT_WEEK_LABEL_SELECTOR = (
    "#\\30 2_01_lms_00_layer_02 > div > div > div > div.layer_movie_left > "
    "div.layer_box_guide02_01 > h5:nth-child(2) > span"
)
WAIT_SCALE = float(os.getenv("BIOHEALTH_WAIT_SCALE", "0.35"))


def log_info(msg):
    print(f"  ℹ️   {msg}")


def log_ok(msg):
    print(f"  ✅   {msg}")


def log_warn(msg):
    print(f"  ⚠️   {msg}")


def log_step(msg):
    print(f"\n📌  {msg}")


def format_mmss(seconds):
    total = max(0, int(seconds))
    minutes = total // 60
    secs = total % 60
    return f"{minutes:02d}:{secs:02d}"


def pause(seconds):
    time.sleep(max(0.05, seconds * WAIT_SCALE))


def safe_text(driver, selector):
    elems = driver.find_elements(By.CSS_SELECTOR, selector)
    if not elems:
        return ""
    return elems[0].text.strip()


def click_if_exists(driver, selector, timeout=3):
    try:
        elem = WebDriverWait(driver, timeout).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
        )
        driver.execute_script("arguments[0].click();", elem)
        return True
    except TimeoutException:
        return False
    except Exception:
        try:
            elem = driver.find_element(By.CSS_SELECTOR, selector)
            driver.execute_script("arguments[0].click();", elem)
            return True
        except Exception:
            return False


def wait_url_contains(driver, text, timeout=20):
    WebDriverWait(driver, timeout).until(EC.url_contains(text))


def collect_login_error_hint(driver):
    hint_selectors = [
        "#wrap_login .txt_error",
        "#wrap_login .error",
        "#wrap_login .login_error",
        ".swal2-container .swal2-html-container",
        ".alert",
        ".notice",
    ]
    for sel in hint_selectors:
        text = safe_text(driver, sel)
        if text:
            return f"{sel} => {text}"
    return ""


def is_completed(driver):
    total_text = safe_text(driver, POPUP_PROGRESS_TOTAL_SELECTOR)
    current_text = safe_text(driver, POPUP_PROGRESS_CURRENT_SELECTOR)
    if not total_text or not current_text:
        return False
    total_norm = total_text.replace(" ", "")
    current_norm = current_text.replace(" ", "")
    return total_norm == current_norm


def get_course_rows(driver):
    try:
        wrap = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, COURSE_LIST_WRAP))
        )
    except TimeoutException:
        return []

    rows = wrap.find_elements(By.XPATH, "./div")
    valid_rows = []
    for row in rows:
        if row.find_elements(By.XPATH, ".//a"):
            valid_rows.append(row)
    return valid_rows


def extract_progress_from_card(card):
    candidates = [
        "li:nth-child(5) em",
        "li:nth-child(5) div > em",
        "em",
        ".progress em",
    ]
    for sel in candidates:
        elems = card.find_elements(By.CSS_SELECTOR, sel)
        for elem in elems:
            txt = (elem.text or "").strip()
            if "%" in txt:
                return txt
    return ""


def get_result_cards(driver):
    cards = driver.find_elements(By.CSS_SELECTOR, RESULT_CARD_SELECTOR)
    if cards:
        return cards
    return driver.find_elements(By.XPATH, "//*[starts-with(@id,'result-')]")


def wait_popup_open(driver, timeout=6):
    WebDriverWait(driver, timeout).until(
        lambda d: bool(d.find_elements(By.CSS_SELECTOR, POPUP_PROGRESS_TOTAL_SELECTOR))
    )


def open_result_popup_from_card(driver, card, card_id):
    log_info("미완료 항목 팝업 진입 시도")
    click_candidates = [
        "li:nth-child(1) a",
        "li:nth-child(2) a",
        "a",
    ]
    for sel in click_candidates:
        links = card.find_elements(By.CSS_SELECTOR, sel)
        for link in links:
            try:
                driver.execute_script("arguments[0].click();", link)
                wait_popup_open(driver, timeout=4)
                log_ok("미완료 항목 팝업 진입 성공")
                return True
            except Exception:
                continue

    log_warn("미완료 항목 팝업 진입 실패")
    return False


def click_mute(driver):
    if click_if_exists(driver, FIXED_MUTE_SELECTOR, timeout=2):
        log_ok("음소거 버튼 클릭(FIXED)")
        return
    if click_if_exists(driver, FALLBACK_MUTE_SELECTOR, timeout=2):
        log_ok("음소거 버튼 클릭(FALLBACK)")
        return
    try:
        driver.execute_script(
            "var v=document.querySelector('video'); if(v){v.muted=true; return true;} return false;"
        )
        log_ok("음소거 JS 처리")
    except Exception:
        log_warn("음소거 실패(계속 진행)")


def click_complete_confirm_if_exists(driver, timeout=1.2):
    selectors = [
        COMPLETE_CONFIRM_SELECTOR,
        "div.p-dialog-mask button.ly_btn_style.btn_black",
        "div.p-dialog-mask .layer_btn_guide button.btn_black",
    ]
    for sel in selectors:
        if click_if_exists(driver, sel, timeout=timeout):
            log_ok(f"시청 완료 확인 버튼 클릭: {sel}")
            pause(0.2)
            return True
    return False


def get_video_state(driver):
    try:
        state = driver.execute_script(
            """
            var v = document.querySelector('video');
            if (!v) return null;
            return {
                currentTime: v.currentTime || 0,
                duration: v.duration || 0,
                paused: !!v.paused
            };
            """
        )
        return state
    except Exception:
        return None


def get_current_week_label(driver, fallback_week_idx):
    raw = safe_text(driver, CURRENT_WEEK_LABEL_SELECTOR)
    if raw:
        compact = raw.replace(" ", "")
        match = re.search(r"(\d+)\s*주차", compact)
        if match:
            return f"{match.group(1)}주차"
        return raw.strip()
    return f"{fallback_week_idx}주차"


def handle_guide_dialog_and_recover(driver, course_idx):
    guide_nodes = driver.find_elements(By.CSS_SELECTOR, GUIDE_TEXT_SELECTOR)
    if not guide_nodes:
        return False

    guide_text = (guide_nodes[0].text or "").strip()
    log_warn(f"안내 문구 감지: {guide_text or '문구 없음'}")

    confirmed = click_complete_confirm_if_exists(driver, timeout=2.0)
    if not confirmed:
        # 일부 화면에서는 클래스가 다를 수 있어 한 번 더 넓게 시도
        confirmed = click_if_exists(driver, "div.p-dialog-mask button.btn_black", timeout=1.0)
        if confirmed:
            log_ok("안내 문구 확인 버튼 클릭(보조 selector)")
        else:
            log_warn("안내 문구 확인 버튼 클릭 실패")

    moved_home = click_if_exists(driver, HOME_LOGO_IMG_SELECTOR, timeout=3)
    if not moved_home:
        moved_home = click_if_exists(driver, HOME_LOGO_LINK_SELECTOR, timeout=2)
    if moved_home:
        log_ok("헤더 로고 클릭으로 메인 이동")
    else:
        log_warn("헤더 로고 클릭 실패, ST_URL 직접 이동")
        driver.get(ST_URL)

    WebDriverWait(driver, 20).until(
        lambda d: bool(d.find_elements(By.CSS_SELECTOR, COURSE_LIST_WRAP))
        or bool(d.find_elements(By.CSS_SELECTOR, COURSE_STRONG_LIST_SELECTOR))
    )
    log_ok("강좌 목록 페이지 복귀 완료")

    open_course(driver, course_idx)
    pause(0.4)
    log_ok("같은 강좌 재진입 완료, 미시청 강의 재탐색")
    return True


def play_until_completed(driver, poll_sec=10, max_wait_sec=60 * 120):
    log_step("동영상 재생/완료 대기 시작")
    click_if_exists(driver, "button.vjs-big-play-button", timeout=2)
    click_mute(driver)
    click_complete_confirm_if_exists(driver, timeout=0.6)

    start = time.time()
    tick = 0
    watched_seconds = 0.0
    baseline_position = None
    prev_position = None

    while time.time() - start < max_wait_sec:
        tick += 1
        elapsed = int(time.time() - start)
        click_complete_confirm_if_exists(driver, timeout=0.4)
        if is_completed(driver):
            click_complete_confirm_if_exists(driver, timeout=1.2)
            log_ok(f"완료 체크 성공 (시청시간: {format_mmss(watched_seconds)})")
            return True
        try:
            driver.execute_script(
                "var v=document.querySelector('video'); if(v){if(v.paused){v.play();}}"
            )

            state = get_video_state(driver)
            if state:
                current_pos = float(state.get("currentTime", 0.0) or 0.0)
                if baseline_position is None:
                    baseline_position = current_pos
                    prev_position = current_pos
                else:
                    delta = current_pos - float(prev_position or current_pos)
                    # 되감기/점프 등 비정상 케이스는 시청시간 누적에서 제외
                    if 0 < delta < 180:
                        watched_seconds += delta
                    prev_position = current_pos

            if tick % 3 == 0:
                log_info(f"학습진행시간 : {format_mmss(watched_seconds)}")
        except Exception:
            if tick % 3 == 0:
                log_warn("재생 상태 확인 중 JS 예외 발생(재시도)")
            pass
        time.sleep(poll_sec)
    log_warn(
        f"최대 대기 시간 초과 ({max_wait_sec}초) - 시청시간: {format_mmss(watched_seconds)}"
    )
    return False


def login(driver, user_id, user_pw):
    log_step("로그인 페이지 접속")
    driver.get(LOGIN_URL)
    wait = WebDriverWait(driver, 20)

    id_candidates = ["input[name='id']", "#id", "#userid", "input[type='text']"]
    pw_candidates = ["input[name='password']", "#password", "input[type='password']"]
    submit_candidates = [
        LOGIN_SUBMIT_SELECTOR,
        "#wrap_login button[type='submit']",
        "#wrap_login div.btn_login_submit > button",
        "button[type='submit']",
        "input[type='submit']",
    ]

    id_elem = None
    for sel in id_candidates:
        elems = driver.find_elements(By.CSS_SELECTOR, sel)
        if elems:
            id_elem = elems[0]
            break
    if not id_elem:
        raise RuntimeError("아이디 입력창을 찾지 못했습니다.")

    pw_elem = None
    for sel in pw_candidates:
        elems = driver.find_elements(By.CSS_SELECTOR, sel)
        if elems:
            pw_elem = elems[0]
            break
    if not pw_elem:
        raise RuntimeError("비밀번호 입력창을 찾지 못했습니다.")

    id_elem.clear()
    id_elem.send_keys(user_id)
    log_ok("아이디 입력 완료")
    pw_elem.clear()
    pw_elem.send_keys(user_pw)
    log_ok("비밀번호 입력 완료")

    submitted = False
    for sel in submit_candidates:
        if click_if_exists(driver, sel, timeout=2):
            submitted = True
            log_ok("로그인 버튼 클릭 성공")
            break
    if not submitted:
        pw_elem.send_keys(Keys.ENTER)
        log_info("버튼 탐색 실패로 엔터 제출 시도")

    try:
        WebDriverWait(driver, 30).until(
            lambda d: ("/st/" in d.current_url)
            or (d.current_url.rstrip("/") == ST_URL.rstrip("/"))
            or bool(d.find_elements(By.CSS_SELECTOR, COURSE_LIST_WRAP))
        )
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, COURSE_LIST_WRAP)))
    except TimeoutException as exc:
        current_url = driver.current_url
        hint = collect_login_error_hint(driver)
        log_warn(f"로그인 후 페이지 전환 실패 (현재 URL: {current_url})")
        if hint:
            log_warn(f"로그인 실패 힌트: {hint}")
        raise RuntimeError(
            "로그인 제출은 되었지만 /st/ 페이지로 이동하지 못했습니다. "
            "아이디/비밀번호 또는 로그인 버튼 선택자를 확인하세요."
        ) from exc

    log_ok("로그인 성공 및 /st/ 진입 완료")


def count_courses(driver):
    return len(get_course_rows(driver))


def open_course(driver, course_idx):
    log_step(f"{course_idx}번 강좌 진입 시도")
    rows = get_course_rows(driver)
    if course_idx < 1 or course_idx > len(rows):
        raise RuntimeError(
            f"{course_idx}번 강좌가 범위를 벗어났습니다. 탐지된 개수: {len(rows)}"
        )

    row = rows[course_idx - 1]
    title = ""
    title_nodes = row.find_elements(By.XPATH, ".//strong")
    if title_nodes:
        title = title_nodes[0].text.strip()

    anchor_candidates = row.find_elements(By.XPATH, ".//a[.//strong]") or row.find_elements(
        By.XPATH, ".//a"
    )
    if not anchor_candidates:
        raise RuntimeError(f"{course_idx}번 강좌에서 클릭 가능한 링크를 찾지 못했습니다.")

    driver.execute_script("arguments[0].click();", anchor_candidates[0])
    WebDriverWait(driver, 8).until(
        lambda d: bool(get_result_cards(d))
        or bool(d.find_elements(By.CSS_SELECTOR, POPUP_WEEK_ITEM_SELECTOR))
    )
    log_ok(f"[강좌 {course_idx}] 진입 완료 ({title or '제목없음'})")


def process_popup_lectures(driver, course_idx):
    log_step("팝업 내 주차/강의 순회 시작")
    any_played = False
    weeks = driver.find_elements(By.CSS_SELECTOR, POPUP_WEEK_ITEM_SELECTOR)
    if not weeks:
        log_warn("팝업에서 주차 목록을 찾지 못했습니다.")
        return any_played, False

    for week_idx, week in enumerate(weeks, start=1):
        if handle_guide_dialog_and_recover(driver, course_idx):
            return any_played, True
        click_complete_confirm_if_exists(driver, timeout=0.4)
        log_info(f"주차별 미수강 강좌 확인")
        lecture_links = week.find_elements(By.CSS_SELECTOR, "div > a") or week.find_elements(
            By.CSS_SELECTOR, "a"
        )
        if not lecture_links:
            log_info(f"- 주차 {week_idx} 강의 링크 없음")
            continue

        for lec_idx, lecture_link in enumerate(lecture_links, start=1):
            if handle_guide_dialog_and_recover(driver, course_idx):
                return any_played, True
            click_complete_confirm_if_exists(driver, timeout=0.4)
            try:
                driver.execute_script("arguments[0].click();", lecture_link)
            except Exception:
                log_warn(f"- 강의 {lec_idx} 클릭 실패, 다음으로 이동")
                continue

            pause(0.3)
            if handle_guide_dialog_and_recover(driver, course_idx):
                return any_played, True
            click_complete_confirm_if_exists(driver, timeout=0.6)
            week_label = get_current_week_label(driver, week_idx)
            done = is_completed(driver)
            log_info(
                f"- {week_label} {lec_idx}번 동영상 완료여부: {'완료' if done else '미완료'}"
            )
            if done:
                click_complete_confirm_if_exists(driver, timeout=1.0)
                continue

            played = play_until_completed(driver)
            any_played = any_played or played
            if handle_guide_dialog_and_recover(driver, course_idx):
                return any_played, True
            click_complete_confirm_if_exists(driver, timeout=1.2)
            log_info(
                f"- {week_label} {lec_idx}번 동영상 재생 결과: {'완료' if played else '시간초과'}"
            )

    log_ok("팝업 내 강의 순회 종료")
    return any_played, False


def close_popup(driver):
    log_info("팝업 닫기 시도")
    click_complete_confirm_if_exists(driver, timeout=0.8)
    close_candidates = [
        "[id*='layer_02'] button.close",
        "[id*='layer_02'] .btn_close",
        "[id*='layer_02'] a.close",
        "button.close",
        ".btn_close",
    ]
    for sel in close_candidates:
        if click_if_exists(driver, sel, timeout=1):
            pause(0.2)
            log_ok(f"팝업 닫기 성공: {sel}")
            return
    try:
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        log_ok("ESC로 팝업 닫기 시도 완료")
    except Exception:
        log_warn("팝업 닫기 실패(ESC 불가)")
    pause(0.2)


def process_course(driver, course_idx):
    log_step(f"[강좌 {course_idx}] 처리 시작")
    open_course(driver, course_idx)
    pause(0.4)

    cards = get_result_cards(driver)
    if not cards:
        log_warn("강좌 상세에서 result 카드 목록을 찾지 못했습니다.")
    else:
        log_info(f"{len(cards)}주차 강의 탐지")

    has_incomplete = False
    safety_count = 0
    while True:
        safety_count += 1
        if safety_count > 100:
            log_warn("주차 강의 순회 안전 한도 도달, 다음 강좌로 이동")
            break
        if handle_guide_dialog_and_recover(driver, course_idx):
            continue

        cards = get_result_cards(driver)
        target = None
        for card in cards:
            progress_text = extract_progress_from_card(card)
            if progress_text == "100%":
                continue
            target = card
            break

        if not target:
            break

        has_incomplete = True
        card = target
        card_id = card.get_attribute("id") or "result-unknown"
        log_warn("미완료 동영상 감지 -> 팝업 진입")
        opened = open_result_popup_from_card(driver, card, card_id)
        if not opened:
            break

        _, recovered = process_popup_lectures(driver, course_idx)
        if recovered:
            log_info("안내 문구 처리 후 강좌 재진입됨, 주차 강의 재탐색")
            continue
        close_popup(driver)
        pause(0.4)

    if not has_incomplete:
        log_ok(f"[강좌 {course_idx}] 모든 항목이 이미 100%")

    driver.get(ST_URL)
    WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, COURSE_LIST_WRAP))
    )
    log_ok(f"[강좌 {course_idx}] 처리 종료, 목록 복귀")


def main():
    log_step("BioHealth 자동 수강 매크로 시작")
    load_dotenv()
    user_id = os.getenv("HEALTHID")
    user_pw = os.getenv("HEALTHPASSWORD")

    if not user_id or not user_pw:
        raise RuntimeError(".env에서 HEALTHID/HEALTHPASSWORD를 찾지 못했습니다.")

    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-popup-blocking")
    driver = webdriver.Chrome(options=options)
    driver.implicitly_wait(1)
    log_ok("Chrome 드라이버 실행 완료")

    try:
        login(driver, user_id, user_pw)

        course_count = count_courses(driver)
        log_info(f"강좌 개수 탐지: {course_count}")
        if course_count <= 0:
            log_warn("강좌를 찾지 못했습니다. 선택자를 확인하세요.")
            return

        for i in range(1, course_count + 1):
            try:
                process_course(driver, i)
            except Exception as e:
                log_warn(f"[강좌 {i}] 처리 중 오류: {e}")
                driver.get(ST_URL)
                pause(0.4)

        log_ok("전체 강좌 순회 종료")
    finally:
        log_step("브라우저 종료")
        try:
            driver.quit()
        except InvalidSessionIdException:
            log_warn("브라우저 세션이 이미 종료되어 quit 생략")
        log_ok("매크로 종료")


if __name__ == "__main__":
    main()
