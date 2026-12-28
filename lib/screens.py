import pygame
from time import time

from lib.cell import CellStorage
from lib.context import UIContext
from lib.keyboard import update_key, get_keyboard_key
from lib.music import stop_music
from lib.rect import blit_text
from globals import Global


def draw_info(context, screen):
    if context.surf is None:
        context.surf = pygame.Surface((context.info_rect.width(), 3 * screen.get_height()))
        context.surf.fill(CellStorage.colors["white"])
        blit_text(context.surf, Global.INFO_TEXT, (0, 0), pygame.font.SysFont('Courier New', 22))
    x, y = context.play_box.pos()
    screen.blit(context.surf, (x, y + context.play_box.height()),
                (0, context.shift_info_text_y, *context.surf.get_size()))


def _frame_interval(context):
    if context.refresh_rate > 0:
        return max(Global.dt, 1 / context.refresh_rate)
    return Global.dt


def _seeking(context):
    return context.keyboard['v'].is_pressed or context.keyboard['b'].is_pressed


def _paint_at(context, pos, *, click=False, inventory=False):
    cell = CellStorage.get_ij(*pos, s2=inventory)
    # A click toggles once. Dragging starts as soon as the pointer enters
    # another cell, even when both events arrive in the same frame.
    if not click and (context.drag_cell is None or cell == context.drag_cell):
        return
    context.drag_cell = cell
    if inventory:
        CellStorage.edit_pattern(*cell, toggle=click)
    else:
        CellStorage.paint(*cell, fake=context.fake_drawing, toggle=click)


def _wait_ms(context):
    # Wake for input immediately, or for the earliest active timer.
    now = time()
    delay = 1.0
    if context.save.light:
        delay = min(delay, context.save.timer + 0.16 - now)
    if context.running_screen == 1:
        if not CellStorage.pause or _seeking(context):
            delay = min(delay, Global.t + _frame_interval(context) - now)
        if any(context.keyboard[k].is_pressed for k in '67'):
            delay = min(delay, Global.t_ui + Global.dt_ui - now)
        if context.slow_mode and not _seeking(context) and CellStorage.history.next_missing() is not None:
            delay = 0
    return max(0, int(delay * 1000))


def update_screen(context: UIContext) -> None:
    timeout = 0 if context.redraw else _wait_ms(context)
    events = []
    if timeout:
        first = pygame.event.wait(timeout)
        if first.type != pygame.NOEVENT:
            events.append(first)
    events.extend(pygame.event.get())
    redraw = context.redraw or bool(events) or context.save.light
    context.redraw = False
    if context.running_screen == 1:
        update_screen1(context, events, redraw)
    elif redraw:
        update_screen2(context, events)


def update_screen1(context: UIContext, events, redraw):
    was_paused = CellStorage.pause
    was_seeking = _seeking(context)
    initial_frame = CellStorage.history.frame
    placed = False
    for event in events:
        if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
            context.running = False

        update_key(event, context.keyboard)

        if event.type == pygame.KEYDOWN:
            key = get_keyboard_key(event)
            if key in list('12345'):
                CellStorage.set_color(context.colors[int(key) - 1])
                context.fake_drawing = False
            elif key == '0':
                CellStorage.set_color('fake')
                context.fake_drawing = True
            elif key == 'w':
                context.slow_mode = not context.slow_mode
            elif key == 'r':
                CellStorage.rotate()
            elif key == 't':
                CellStorage.update_transparency_mode()
            elif key == 'i':
                context.s2_inv.action(as_btn=False)
            elif key == 'h':
                Global.hidden_mode = (Global.hidden_mode + 1) % 3
            elif key == 'esc':
                context.running = False
            elif key == 'F1':
                context.info.action(as_btn=False)
            elif key == 'e':
                context.eraser.action(as_btn=False)
            elif key == 'p':
                CellStorage.update_draw_mode()
            elif key == 'g':
                CellStorage.grid_mode = not CellStorage.grid_mode
            elif key == 'space':
                context.play_box.action(as_btn=False)
            elif key == 'left':
                Global.dt = min(2 * Global.dt, 4)
                Global.dt_music = max(2 * Global.dt, 1 / 2 ** 3)
            elif key == 'right':
                Global.dt = max(Global.dt / 2, 1 / 2 ** 7)
                Global.dt_music = max(2 * Global.dt, 1 / 2 ** 3)
            elif key == '6':
                CellStorage.decrease_default_transparency()
            elif key == '7':
                CellStorage.increase_default_transparency()
            elif key == 'v':
                CellStorage.left_frame()
            elif key == 'b':
                CellStorage.right_frame()
            elif key == 'm':
                Global.use_music = not Global.use_music
                if not Global.use_music:
                    stop_music()

            elif key == 'k':
                CellStorage.clear(fake=context.keyboard['ctrl'].is_pressed)
            elif key == 's' and context.keyboard['ctrl'].is_pressed:
                context.save.launch()
            elif key == 'z' and context.keyboard['ctrl'].is_pressed:
                context.save.upd_by_file(full=False)

        if event.type == pygame.KEYDOWN and event.key == pygame.K_UP:
            CellStorage.set_next_figure()
        if event.type == pygame.KEYDOWN and event.key == pygame.K_DOWN:
            CellStorage.set_prev_figure()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 4:
            x, y = event.pos
            if context.print_info and context.info_rect.collide_point(x, y):
                context.shift_info_text_y += 10
            else:
                CellStorage.resize(2)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 5:
            x, y = event.pos
            if context.print_info and context.info_rect.collide_point(x, y):
                context.shift_info_text_y -= 10
            else:
                CellStorage.resize(1 / 2)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 2:
            CellStorage.update_draw_mode()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            context.drag_cell = None
            x, y = event.pos
            for btn in context.buttons1:
                if btn.collide_point(x, y):
                    btn.active = True
                    break
            else:
                _paint_at(context, event.pos, click=True)
                placed = True
        if event.type == pygame.WINDOWFOCUSLOST or (event.type == pygame.MOUSEBUTTONUP and event.button == 1):
            context.drag_cell = None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            context.right_click_moving = True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 3:
            context.right_click_moving = False

        if event.type == pygame.MOUSEMOTION:
            _paint_at(context, event.pos)
            if context.right_click_moving:
                CellStorage.x += event.rel[0]
                CellStorage.y += event.rel[1]

    for btn in context.buttons1:
        btn.action()

    if context.running_screen != 1 or not context.running:
        return

    now = time()
    interval = _frame_interval(context)
    seeking = _seeking(context)
    if was_paused != CellStorage.pause or was_seeking != seeking or CellStorage.history.frame != initial_frame:
        Global.t = now
    if placed and now >= Global.t + interval:
        # Present the newly placed pattern before its first generation.
        Global.t = now
    elif now >= Global.t + interval:
        if context.keyboard['v'].is_holding() or context.keyboard['b'].is_holding():
            CellStorage.history.move(-1 if context.keyboard['v'].hold else 1)
            redraw = True
        elif not seeking and not CellStorage.pause:
            CellStorage.right_frame()
            redraw = True
        # Keep the cadence through timer jitter. After a stall drop elapsed
        # time, never generations, so every phase gets its own display update.
        Global.t += interval
        if now >= Global.t + interval:
            Global.t = now

    if now - Global.t_ui >= Global.dt_ui:
        if context.keyboard['6'].is_holding():
            CellStorage.decrease_default_transparency()
            redraw = True
        if context.keyboard['7'].is_holding():
            CellStorage.increase_default_transparency()
            redraw = True
        Global.t_ui = now

    if now - Global.t_music >= Global.dt_music and Global.use_music:
        if not seeking and not CellStorage.pause:
            CellStorage.play_music(Global.dt_music * 2)
        Global.t_music = now

    if context.slow_mode and not seeking and not events:
        CellStorage.history.prefetch()
    if not redraw:
        return

    for button in context.buttons1:
        button.hidden = Global.hidden_mode == 2 or (Global.hidden_mode == 1 and button is context.play_box)

    screen = CellStorage.screen
    screen.fill(CellStorage.colors["white"])
    CellStorage.draw_field()
    i, j = CellStorage.mouse_cell_coord()
    CellStorage.draw_pale(i, j)
    if CellStorage.grid_mode:
        CellStorage.draw_grid()

    if context.print_info:
        draw_info(context, screen)

    context.save.dis_light()
    context.s2_inv.set_color("black")
    context.eraser.set_color("red" if CellStorage.erase_mode else "black")
    context.play_box.set_color("black" if CellStorage.pause else "red")
    context.info.set_color("red" if context.print_info else "black")
    context.music_switch.set_color("red" if Global.use_music else "black")
    context.slow_switch.hidden |= not context.slow_mode

    for b in context.buttons1:
        b.blit()

    if Global.hidden_mode == 0:
        speed = f'{1 / Global.dt:g} FPS'
        if interval > Global.dt:
            speed += f' ({context.refresh_rate} Hz)'
        blit_text(screen, speed, (
            context.play_box.pos()[0] + context.play_box.width(),
            context.play_box.pos()[1] + context.play_box.height() // 4), context.font)

    pygame.display.update()


def update_screen2(context: UIContext, events):
    for event in events:
        if event.type == pygame.QUIT:
            context.running = False

        update_key(event, context.keyboard)

        if event.type == pygame.KEYDOWN:
            key = get_keyboard_key(event)
            if key in list('12345'):
                CellStorage.set_color(context.colors[int(key) - 1])
                context.fake_drawing = False
            elif key == 'g':
                CellStorage.grid_mode = not CellStorage.grid_mode
            elif key == '0':
                CellStorage.set_color('fake')
                context.fake_drawing = True
            elif key == 'h':
                Global.hidden_mode = (Global.hidden_mode + 1) % 3
            elif key == 'r':
                CellStorage.rotate()
            elif key in ('i', 'esc'):
                context.s2_inv.action(as_btn=False)
            elif key == 'F1':
                context.info.action(as_btn=False)
            elif key == 'e':
                context.eraser.action(as_btn=False)
            elif key == 's' and context.keyboard['ctrl'].is_pressed:
                context.save.action(as_btn=False)
            elif key == 'k':
                CellStorage.patterns[CellStorage.pattern_index].clear()
            elif key == 'left':
                CellStorage.set_prev_figure(s2=True)
            elif key == 'right':
                CellStorage.set_next_figure(empty_allow=True, s2=True)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            context.drag_cell = None
            x, y = event.pos
            if context.s2_left.collide_point(x, y):
                CellStorage.set_prev_figure(s2=True)
            elif context.s2_right.collide_point(x, y):
                CellStorage.set_next_figure(empty_allow=True, s2=True)
            elif context.to_s1_text.collide_point(x, y) or context.s2_inv.collide_point(x, y):
                context.s2_inv.active = True
            elif context.eraser.collide_point(x, y):
                context.eraser.active = True
            elif context.info.collide_point(x, y):
                context.info.active = True
            elif context.save.collide_point(x, y):
                context.save.launch()
            else:
                _paint_at(context, event.pos, click=True, inventory=True)
        if event.type == pygame.WINDOWFOCUSLOST or (event.type == pygame.MOUSEBUTTONUP and event.button == 1):
            context.drag_cell = None

        if event.type == pygame.MOUSEMOTION:
            _paint_at(context, event.pos, inventory=True)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 4:
            x, y = event.pos
            if context.print_info and context.info_rect.collide_point(x, y):
                context.shift_info_text_y += 10
            else:
                CellStorage.resize(2, s2=True)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 5:
            x, y = event.pos
            if context.print_info and context.info_rect.collide_point(x, y):
                context.shift_info_text_y -= 10
            else:
                CellStorage.resize(1 / 2, s2=True)

    for btn in context.buttons2:
        btn.action()

    if context.running_screen != 2 or not context.running:
        return
    screen = CellStorage.screen
    screen.fill(CellStorage.colors["white"])
    CellStorage.s_draw(0, 0, CellStorage.colors['gray'], s2=True)
    CellStorage.draw_figure(s2=True)
    context.to_s1_text.blit()
    context.s2_inv.set_color("red")
    context.eraser.set_color("red" if CellStorage.erase_mode else "black")
    context.info.set_color("red" if context.print_info else "black")
    context.save.dis_light()
    for btn in context.buttons2:
        btn.blit()
    if CellStorage.grid_mode:
        CellStorage.draw_grid(s2=True)
    if context.print_info:
        draw_info(context, screen)
    pygame.display.flip()


def screen_quit_1(context: UIContext):
    context.drag_cell, context.right_click_moving, CellStorage.erase_mode = None, False, False
    for _btn in context.buttons1:
        _btn.hidden = False


def screen_quit_2(context: UIContext):
    CellStorage.update_figures()
    screen_quit_1(context)


def to_screen(sc: int, context: UIContext):
    context.redraw = True
    Global.t = time()
    if context.running_screen == sc:
        if sc == 2:
            screen_quit_2(context)
        context.running_screen = 1
        CellStorage.enter_s1()
        return
    elif context.running_screen == 1:
        screen_quit_1(context)
    elif context.running_screen == 2:
        screen_quit_2(context)
    context.running_screen = sc

    if sc == 1:
        CellStorage.enter_s1()
    elif sc == 2:
        CellStorage.enter_s2()
