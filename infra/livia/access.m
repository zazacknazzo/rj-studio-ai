// Local operator launcher. No credentials in the bundle, logs or command line.
#import <Cocoa/Cocoa.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>

static NSArray<NSString *> *credentials(NSString *root, NSString *name) {
    NSString *path = [root stringByAppendingPathComponent:name];
    int fd = open(path.fileSystemRepresentation, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
    if (fd < 0) return nil;
    struct stat st;
    char buf[1024];
    ssize_t n = -1;
    if (!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == getuid()
            && !(st.st_mode & 0077) && st.st_size > 0 && st.st_size < (off_t)sizeof buf)
        n = read(fd, buf, sizeof buf);
    close(fd);
    if (n <= 0 || n != st.st_size) return nil;
    NSString *text = [[NSString alloc] initWithBytes:buf length:n encoding:NSUTF8StringEncoding];
    NSArray *lines = [[text stringByTrimmingCharactersInSet:NSCharacterSet.newlineCharacterSet]
        componentsSeparatedByString:@"\n"];
    if (lines.count != 2 || ![lines[0] length] || ![lines[1] length]) return nil;
    return lines;
}

static NSAlert *dialog(NSString *title, NSString *message) {
    NSAlert *alert = [NSAlert new];
    alert.messageText = title;
    alert.informativeText = message;
    alert.alertStyle = NSAlertStyleInformational;
    return alert;
}

static void showAccess(NSString *title, NSArray<NSString *> *pair) {
    if (!pair) {
        [dialog(title, @"O acesso local está indisponível. Use “Esqueci minha senha” no painel.") runModal];
        return;
    }
    BOOL visible = NO;
    for (;;) {
        NSString *msg = [NSString stringWithFormat:@"Login\n%@\n\nSenha\n%@", pair[0],
                         visible ? pair[1] : @"••••••••••••"];
        NSAlert *alert = dialog(title, msg);
        [alert addButtonWithTitle:@"Fechar"];
        [alert addButtonWithTitle:@"Copiar senha"];
        [alert addButtonWithTitle:visible ? @"Ocultar senha" : @"Mostrar senha"];
        NSModalResponse choice = [alert runModal];
        if (choice == NSAlertThirdButtonReturn) { visible = !visible; continue; }
        if (choice == NSAlertSecondButtonReturn) {
            NSPasteboardItem *item = [NSPasteboardItem new];
            [item setString:@"" forType:@"org.nspasteboard.ConcealedType"];
            [item setString:@"" forType:@"org.nspasteboard.TransientType"];
            [item setString:pair[1] forType:NSPasteboardTypeString];
            NSPasteboard *board = NSPasteboard.generalPasteboard;
            [board prepareForNewContentsWithOptions:NSPasteboardContentsCurrentHostOnly];
            if (![board writeObjects:@[item]]) {
                [dialog(title, @"Não foi possível copiar. Use “Mostrar senha”.") runModal];
                continue;
            }
        }
        break;
    }
}

int main(int argc, const char **argv) {
    @autoreleasepool {
        NSString *root = [[NSBundle mainBundle] objectForInfoDictionaryKey:@"LiviaPrivateDirectory"];
        if (!root.isAbsolutePath) return 2;
        NSArray *files = @[@"operator.txt", @"reader.txt", @"pilot/admin.txt"];
        if (argc == 2 && !strcmp(argv[1],"--check")) {
            for (NSString *name in files) if (!credentials(root,name)) return 1;
            return 0;
        }
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        [NSApp activateIgnoringOtherApps:YES];
        NSAlert *menu = dialog(@"Lívia · RJ Studio", @"Selecione o que deseja abrir neste Mac.");
        NSPopUpButton *list = [[NSPopUpButton alloc] initWithFrame:NSMakeRect(0,0,320,28) pullsDown:NO];
        [list addItemsWithTitles:@[@"Acesso de operador", @"Acesso de leitura",
            @"Administração da plataforma", @"Abrir painel", @"Caixa de recuperação"]];
        menu.accessoryView = list;
        [menu addButtonWithTitle:@"Continuar"];
        [menu addButtonWithTitle:@"Cancelar"];
        if ([menu runModal] != NSAlertFirstButtonReturn) return 0;
        NSInteger selected = list.indexOfSelectedItem;
        if (selected >= 0 && selected < 3)
            showAccess(list.titleOfSelectedItem, credentials(root,files[selected]));
        else if (selected == 3)
            [NSWorkspace.sharedWorkspace openURL:[NSURL URLWithString:@"http://127.0.0.1:4185/"]];
        else if (selected == 4)
            [NSWorkspace.sharedWorkspace openURL:[NSURL fileURLWithPath:
                [root stringByAppendingPathComponent:@"pilot/mail"] isDirectory:YES]];
    }
    return 0;
}
