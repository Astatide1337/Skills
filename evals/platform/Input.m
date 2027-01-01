#import <UIKit/UIKit.h>
#include <stdio.h>
#include <stdlib.h>
@interface Editor : UIResponder <UIApplicationDelegate>
@property(nonatomic, strong) UITextField *city;
@end
@implementation Editor
- (void)edit:(UIButton *)sender { self.city.text = @"Newark"; }
- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)options {
        Editor *editor = self;
        editor.city = [[UITextField alloc] initWithFrame:CGRectMake(0, 0, 180, 40)];
        UIButton *button = [UIButton buttonWithType:UIButtonTypeSystem];
        [button addTarget:editor action:@selector(edit:) forControlEvents:UIControlEventTouchUpInside];
        [button sendActionsForControlEvents:UIControlEventTouchUpInside];
        if (![editor.city.text isEqualToString:@"Newark"]) exit(1);
        puts("UIKit action passed");
        exit(0);
}
@end
int main(int argc, char **argv) {
    @autoreleasepool { return UIApplicationMain(argc, argv, nil, @"Editor"); }
}
