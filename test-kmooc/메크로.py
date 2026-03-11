from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
from selenium.common.exceptions import TimeoutException
from dotenv import load_dotenv
import os
import re

load_dotenv()

USER_ID = os.getenv("KMOOCMAIL")
USER_PW = os.getenv("KMOOCPASSWORD")
target_course_name = "혁신 경영을 위한 다양성 전략"

## money making financial managemen
## 돈 버는 재무관리

## Artificial intelligence and social venture business model
## 인공지능 기반 소셜벤처의 비즈니스 모델 개발

## Diversity Strategy for Innovative Management
## 혁신 경영을 위한 다양성 전략

## Understanding and Application of Risk Management
## 리스크 관리의 이해 및 응용

## Fundamentals of Big Data Analytics: Concepts, Techniques and Practices
## 빅데이터의 세계, 원리와 응용


options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--disable-popup-blocking")
driver = webdriver.Chrome(options=options)

def parse_time_to_seconds(time_str):
    """시간 문자열을 초로 변환 (MM:SS 또는 HH:MM:SS 형식)"""
    try:
        time_str = time_str.strip()
        parts = list(map(int, time_str.split(":")))
        
        if len(parts) == 3:
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
        elif len(parts) == 2:
            return parts[0] * 60 + parts[1]
        elif len(parts) == 1:
            return parts[0]
    except Exception as e:
        print(f"  ⚠️ 시간 파싱 오류: {time_str} - {e}")
    return 0

def format_seconds(seconds):
    """초를 MM:SS 또는 HH:MM:SS 형식으로 변환"""
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"

def play_video_with_time(driver, total_seconds, time_display):
    """동영상 재생 및 완료 대기"""
    try:
        print(f"  ⏳ 새 창이 열렸습니다. Alert 자동 처리 대기 중...")
        
        # Alert 자동 처리 (이미 시청한 영상인 경우)
        try:
            WebDriverWait(driver, 5).until(EC.alert_is_present())
            alert = driver.switch_to.alert
            alert_text = alert.text
            print(f"  ⚠️ Alert 감지: {alert_text}")
            alert.accept()
            print(f"  ✅ Alert 자동 확인 완료")
        except TimeoutException:
            print(f"  ℹ️ Alert 없음 - 정상 진행")
        except Exception as e:
            print(f"  ⚠️ Alert 처리 중 오류: {e}")
        
        # 재생 버튼 클릭
        try:
            play_btn = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "button.vjs-big-play-button"))
            )
            play_btn.click()
            print(f"  ▶ 재생 시작")
        except:
            driver.execute_script("var video = document.querySelector('video'); if(video) video.play();")
            print(f"  ▶ 재생 시작 (JS)")
        
        # 자동 음소거
        try:
            mute_result = driver.execute_script("""
                var video = document.querySelector('video');
                if (video) {
                    video.muted = true;
                    return true;
                }
                return false;
            """)
            if mute_result:
                print(f"  🔇 자동 음소거 완료")
            else:
                print(f"  ⚠️ 음소거 실패")
        except Exception as e:
            print(f"  ⚠️ 음소거 오류: {e}")
        
        # 2배속 설정
        speed_success = False
        try:
            speed_result = driver.execute_script("""
                var video = document.querySelector('video');
                if (video) {
                    video.playbackRate = 2.0;
                    return video.playbackRate;
                }
                return 0;
            """)
            if speed_result == 2.0:
                print(f"  ⚡ 2배속 설정 완료")
                speed_success = True
            else:
                print(f"  ⚠️ 2배속 설정 실패 (현재: {speed_result}x)")
        except Exception as e:
            print(f"  ⚠️ 2배속 설정 오류: {e}")
        
        # 모니터링 주기 설정
        check_interval = 10 if speed_success else 30
        print(f"  ⏱️ 모니터링 주기: {check_interval}초")

        # 동영상 재생 시간 주기적으로 체크
        print(f"  ⏰ 동영상 재생 모니터링 시작 (예상시간: {time_display} = {total_seconds}초)")
        
        video_ended = False
        max_wait_time = total_seconds + 120
        elapsed_time = 0
        last_current_time = 0
        stuck_count = 0
        
        while elapsed_time < max_wait_time:
            time.sleep(check_interval)
            elapsed_time += check_interval
            
            try:
                video_info = driver.execute_script("""
                    var video = document.querySelector('video');
                    if (video) {
                        return {
                            currentTime: Math.floor(video.currentTime),
                            duration: Math.floor(video.duration),
                            ended: video.ended,
                            paused: video.paused
                        };
                    }
                    return null;
                """)
                
                if video_info:
                    current = video_info['currentTime']
                    duration = video_info['duration']
                    ended = video_info['ended']
                    paused = video_info['paused']
                    
                    if current == last_current_time and not ended:
                        stuck_count += 1
                        stuck_threshold = 2 if check_interval == 30 else 6
                        if stuck_count >= stuck_threshold:
                            print(f"    ⚠️ 재생이 멈춘 것 같습니다. 재생 재시도...")
                            driver.execute_script("var video = document.querySelector('video'); if(video) video.play();")
                            stuck_count = 0
                    else:
                        stuck_count = 0
                    
                    last_current_time = current
                    
                    if duration > 0:
                        progress = (current / duration) * 100
                        remaining = duration - current
                        print(f"    ⏱️ {format_seconds(current)} / {format_seconds(duration)} ({progress:.1f}%) - 남은시간: {format_seconds(remaining)}")
                        
                        if progress >= 100 or current >= duration:
                            print(f"    ✅ 동영상 100% 이상 재생 완료")
                            video_ended = True
                            break
                    else:
                        print(f"    ⏱️ {format_seconds(current)} 재생 중... (총 시간: {time_display})")
                        
                        if total_seconds > 0 and current >= total_seconds:
                            print(f"    ✅ 예상 시간의 100% 이상 재생 완료")
                            video_ended = True
                            break

                    if ended:
                        print(f"    ✅ 동영상 재생 완료 (ended 신호)")
                        video_ended = True
                        break
                else:
                    print("    ⚠️ 비디오 정보를 가져올 수 없습니다.")
            except Exception as js_e:
                print(f"    ⚠️ JS 실행 오류: {js_e}")
        
        if not video_ended:
            print(f"  ⏰ 최대 대기 시간 도달 ({format_seconds(max_wait_time)})")
        
        print(f"  ✅ 동영상 재생 완료 (모니터링 종료)")
        return True

    except Exception as e:
        print(f"  ⚠️ 재생 오류: {e}")
        return False

try:
    # 로그인
    driver.get("https://www.kmooc.kr")
    WebDriverWait(driver, 20).until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.login"))).click()
    WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.ID, "userid"))).send_keys(USER_ID)
    driver.find_element(By.ID, "password").send_keys(USER_PW)
    driver.find_element(By.CSS_SELECTOR, "button.button_login").click()

    # 로그인 충돌 경고 처리
    try:
        WebDriverWait(driver, 5).until(EC.alert_is_present())
        driver.switch_to.alert.accept()
        print("✅ 로그인 경고 처리")
    except:
        pass

    # 내 강의실 이동
    WebDriverWait(driver, 20).until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.my_class"))).click()

    # 강좌 선택
    course_link = WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.XPATH, f'//a[@class="coursefullname" and contains(text(), "{target_course_name}")]'))
    )
    course_card = course_link.find_element(By.XPATH, "./ancestor::div[contains(@class, 'card-course')]")
    course_card.find_element(By.CSS_SELECTOR, "a.btn-enrol-move").click()
    print("✅ 강좌 이동 성공")

    time.sleep(1)
    
    # 첫 번째 메뉴 클릭
    selectors = [
        "div.block-coursemos ul > li.topmenu-item.expand > ul > li:nth-child(1) > a",
        "li.topmenu-item.expand > ul > li:nth-child(1) > a",
    ]
    for sel in selectors:
        try:
            menu = WebDriverWait(driver, 8).until(EC.presence_of_element_located((By.CSS_SELECTOR, sel)))
            driver.execute_script("arguments[0].click();", menu)
            print("✅ 메뉴 클릭")
            time.sleep(1)
            break
        except:
            continue

    # 미완료 강의 반복 처리
    while True:
        try:
            rows = WebDriverWait(driver, 15).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "#page-content table tbody tr"))
            )
            
            print(f"\n📋 강의 {len(rows)}개 발견")
            incomplete_found = False
            
            for idx, row in enumerate(rows, start=1):
                try:
                    title_cell = None
                    progress_cell = None
                    is_first_lecture = False
                    progress_column = None

                    # 행 구조에 따라 강의 정보 탐색
                    try:
                        # 패턴 1: 챕터 첫 강의 (td[2]에 링크, td[6]에 진행률)
                        title_cell = row.find_element(By.CSS_SELECTOR, "td:nth-child(2)")
                        title_cell.find_element(By.TAG_NAME, "a") # 링크 존재 확인
                        progress_cell = row.find_element(By.CSS_SELECTOR, "td:nth-child(6)")
                        is_first_lecture = True
                        progress_column = 6
                    except:
                        try:
                            # 패턴 2: 일반 강의 (td[1]에 링크, td[5]에 진행률)
                            title_cell = row.find_element(By.CSS_SELECTOR, "td:nth-child(1)")
                            title_cell.find_element(By.TAG_NAME, "a") # 링크 존재 확인
                            progress_cell = row.find_element(By.CSS_SELECTOR, "td:nth-child(5)")
                            is_first_lecture = False
                            progress_column = 5
                        except:
                            # 비디오 강의 행이 아니면 건너뛰기
                            continue
                    
                    title_text = title_cell.text.strip()
                    progress_text = progress_cell.text.strip()
                    
                    # 동영상 시간 정보 가져오기
                    video_seconds = 0
                    video_time_str = "알 수 없음"
                    
                    # "콘텐츠 길이" 컬럼에서 시간 정보 가져오기
                    time_col = 3 if is_first_lecture else 2
                    try:
                        content_length_cell = row.find_element(By.CSS_SELECTOR, f"td:nth-child({time_col})")
                        video_time_str = content_length_cell.text.strip()
                        video_seconds = parse_time_to_seconds(video_time_str)
                    except:
                        pass # 시간 못찾아도 기본값으로 진행

                    lecture_type = "챕터첫강좌" if is_first_lecture else "일반강좌"
                    print_str = f"{idx}. {title_text} - {progress_text} [{lecture_type}] [진행률컬럼:{progress_column}]"

                    if video_seconds > 0:
                        print(f"{print_str} (시간: {video_time_str} = {video_seconds}초)")
                    else:
                        video_seconds = 1800  # 기본값 30분
                        print(f"{print_str} (시간: {video_time_str}, 기본값 30분 사용)")
                    
                    # 미완료 강의 판정 및 실행
                    if progress_text.strip() == "100%":
                        print(f"  -> ✅ 완료됨, 건너뜁니다.")
                        continue

                    print(f"  -> 🎯 미완료, 재생합니다.")
                    
                    try:
                        title_link = title_cell.find_element(By.TAG_NAME, "a")
                        main_window = driver.current_window_handle
                        title_link.click()
                        print(f"▶ 강의 실행")
                        
                        # 새 창이 열릴 때까지 대기
                        print(f"  ⏳ 새 창 열리는 중...")
                        new_window = None
                        for i in range(20):
                            time.sleep(0.5)
                            if len(driver.window_handles) > 1:
                                for handle in driver.window_handles:
                                    if handle != main_window:
                                        new_window = handle
                                        break
                                if new_window:
                                    break
                        
                        if new_window:
                            driver.switch_to.window(new_window)
                            print(f"  ✅ 새 창으로 자동 전환 완료")
                        else:
                            print(f"  ⚠️ 새 창을 찾을 수 없습니다")
                            continue
                        
                        # 동영상 재생
                        if play_video_with_time(driver, video_seconds, video_time_str):
                            # 창 닫기
                            driver.close()
                            driver.switch_to.window(main_window)
                            
                            # 페이지 새로고침
                            print(f"  🔄 페이지 새로고침...")
                            driver.refresh()
                            time.sleep(1)
                            
                            print("🔄 다음 강의 탐색...\n")
                            time.sleep(1)
                        else:
                            try:
                                driver.close()
                                driver.switch_to.window(main_window)
                            except:
                                pass
                        
                        incomplete_found = True
                        break
                    except Exception as e:
                        print(f"  ⚠️ 강의 실행 오류: {e}")
                        continue
                except Exception as e:
                    print(f"  ⚠️ 행 처리 오류: {e}")
                    continue
            
            if not incomplete_found:
                print("\n🎉 모든 강의 완료!")
                break
                
        except Exception as e:
            print(f"❌ 테이블 처리 오류: {e}")
            break

except Exception as e:
    print(f"❌ 오류: {e}")

finally:
    print("\n🏁 종료")
    driver.quit()